#!/usr/bin/env python3
"""Offline tests for scripts/packet.py and the normalizers in scripts/ats_schema.py.

Run: python3 scripts/test_packet.py   (or python3 -m unittest scripts/test_packet.py)
No network: schemas are hand-made, and answers are a stub dict with a stub matcher.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import ats_schema  # noqa: E402
import packet  # noqa: E402

RESUME = "1 Pending Submission/Acme/Product Manager Intern/Avery_Quinn_Resume.pdf"


def entry(value, confidence="exact"):
    return {"value": value, "confidence": confidence, "aliases": [], "source": "test",
            "section": "test", "question": ""}


ANSWERS = {
    "email": entry("avery.quinn@example.com"),
    "university": entry("University of Oregon"),
    "enrolled": entry("Yes"),
    "pronouns": entry("she/her", confidence="ask"),
    "languages": entry("English, Spanish"),
    "heard": entry("Reed College"),
}


def stub_match(label, answers):
    """Stand-in for answers.match_label: keyword lookup, enough for these tests."""
    text = label.lower()
    if len(text.split()) > 12:   # answers.match_label returns None for labels over 12 words
        return None
    table = [("email", "email"), ("pronoun", "pronouns"), ("enrolled", "enrolled"),
             ("institution", "university"), ("attend", "university"), ("language", "languages"),
             ("heard", "heard")]
    for needle, key in table:
        if needle in text and key in answers:
            return key
    return None


def field(fid, label, ftype, required=False, options=None):
    return {"id": fid, "label": label, "type": ftype, "required": required,
            "options": list(options or []), "value": None}


def run(f, answers=ANSWERS):
    return packet.classify(f, answers, stub_match, RESUME)


class ClassifyTests(unittest.TestCase):
    def test_resume_file_maps_to_file_with_pdf_path(self):
        out = run(field("resume", "Resume/CV", "file", True))
        self.assertEqual(out["status"], "file")
        self.assertEqual(out["value"], RESUME)

    def test_cover_letter_file_is_skipped(self):
        out = run(field("cover_letter", "Cover Letter", "file"))
        self.assertEqual(out["status"], "skip")
        self.assertIsNone(out["value"])

    def test_greenhouse_resume_text_twin_is_skipped(self):
        out = run(field("resume_text", "Resume/CV", "textarea"))
        self.assertEqual(out["status"], "skip")

    def test_sponsorship_is_eligibility_never_filled(self):
        out = run(field("question_1", "Will you now or in the future require sponsorship or transfers "
                        "for employment visa status (e.g., H-1B, TN, F-1 OPT, etc.)?",
                        "combobox", True, ["Yes", "No"]))
        self.assertEqual(out["status"], "eligibility")
        self.assertIsNone(out["value"])
        self.assertIn("auto-filled", out["note"].lower())

    def test_authorization_question_is_eligibility(self):
        out = run(field("27400c35", "Do you live in, and are you legally authorized to work in the "
                        "countries listed in the job posting?", "yesno", True, ["Yes", "No"]))
        self.assertEqual(out["status"], "eligibility")

    def test_exact_email_maps(self):
        out = run(field("_systemfield_email", "Email", "email", True))
        self.assertEqual(out["status"], "mapped")
        self.assertEqual(out["value"], "avery.quinn@example.com")
        self.assertEqual(out["answer_key"], "email")

    def test_long_textarea_without_match_is_free_response(self):
        out = run(field("ea012a1e", "Can you share an example of a project you lead - what was the "
                        "purpose of the project and what was your role?", "textarea", True))
        self.assertEqual(out["status"], "free_response")
        self.assertIsNone(out["value"])
        self.assertIsNone(out["draft"])

    def test_long_text_question_without_match_is_free_response(self):
        out = run(field("q9", "Describe a time you changed your mind about a product decision and "
                        "what evidence moved you", "text", True))
        self.assertEqual(out["status"], "free_response")

    def test_eeo_is_ask_with_candidate_choice_note(self):
        out = run(field("37e6181b_aa", "How do you identify your racial or ethnic background?",
                        "multicheck", False, ["Asian", "White"]))
        self.assertEqual(out["status"], "ask")
        self.assertEqual(out["note"], "EEO: the candidate's choice")

    def test_lever_eeo_id_is_ask_even_without_label(self):
        out = run(field("eeo[veteran]", "Veteran status", "select", False, ["Yes", "No"]))
        self.assertEqual(out["status"], "ask")

    def test_pronouns_is_not_eeo(self):
        out = run(field("565a", "Pronouns", "text"))
        self.assertNotEqual(out["note"], "EEO: the candidate's choice")

    def test_combobox_option_matches_case_insensitively(self):
        answers = dict(ANSWERS, university=entry("UNIVERSITY OF OREGON"))
        out = run(field("b48a", "Which institution do you attend?", "combobox", True,
                        ["Oregon State University", "University of Oregon", "Reed College"]), answers)
        self.assertEqual(out["status"], "mapped")
        self.assertEqual(out["value"], "University of Oregon")

    def test_combobox_without_option_match_asks_and_lists_options(self):
        answers = dict(ANSWERS, university=entry("Reed"))
        out = run(field("b48a", "Which institution do you attend?", "combobox", True,
                        ["Oregon State University", "University of Oregon"]), answers)
        self.assertEqual(out["status"], "ask")
        self.assertIn("matches no option", out["note"])
        self.assertIn("Oregon State University", out["note"])

    def test_yesno_maps_to_option(self):
        out = run(field("31529eab", "Are you currently enrolled at an educational institution?",
                        "yesno", True, ["Yes", "No"]))
        self.assertEqual(out["status"], "mapped")
        self.assertEqual(out["value"], "Yes")

    def test_multicheck_maps_list_of_options(self):
        out = run(field("lang", "Language skills (check all that apply)", "multicheck", True,
                        ["English", "Spanish", "French"]))
        self.assertEqual(out["status"], "mapped")
        self.assertEqual(out["value"], ["English", "Spanish"])

    def test_confidence_ask_is_never_filled(self):
        out = run(field("565a", "Pronouns", "text"))
        self.assertEqual(out["status"], "ask")
        self.assertIsNone(out["value"])
        self.assertEqual(out["answer_key"], "pronouns")

    def test_consent_multicheck_asks_even_when_answers_match(self):
        answers = dict(ANSWERS, heard=entry("I understand"))
        out = run(field("c47a", "I understand that offers of employment are conditional on a "
                        "satisfactory background check", "multicheck", True, ["I understand"]), answers)
        self.assertEqual(out["status"], "ask")
        self.assertEqual(out["note"], "consent or agreement: the candidate decides")

    def test_long_instruction_label_matches_after_trim(self):
        answers = dict(ANSWERS, university=entry("Example State"))
        out = run(field("b48a", "Which institution do you attend? If your institution is not listed, "
                        "please select 'Other' and skip to the next question.", "combobox", True,
                        ["Example State University", "Reed College"]), answers)
        self.assertEqual(out["status"], "ask")
        self.assertEqual(out["answer_key"], "university")

    def test_long_fill_in_text_is_ask_not_free_response(self):
        out = run(field("e175", "If your institution was not listed in the previous question, please "
                        "enter it here.", "text"))
        self.assertEqual(out["status"], "ask")

    def test_accommodation_free_text_mentioning_eeo_words_is_ask(self):
        out = run(field("9253", "Helping you bring your best self to the recruitment process means a lot "
                        "to us. Other than your ethnicity, gender, and disability status, is there anything "
                        "you would like to share with us?", "textarea"))
        self.assertEqual(out["status"], "ask")
        self.assertIn("EEO-adjacent", out["note"])

    def test_short_required_text_without_answer_asks(self):
        out = run(field("q13", "Where are you currently located?", "text", True))
        self.assertEqual(out["status"], "ask")
        self.assertIn("no answers.md match", out["note"])

    def test_unknown_file_is_ask(self):
        out = run(field("transcript", "Upload your transcript", "file"))
        self.assertEqual(out["status"], "ask")


class PacketFileTests(unittest.TestCase):
    def test_render_has_needs_you_and_verbatim_free_response(self):
        question = ("Can you share an example of a project you lead - what was the purpose of the "
                    "project and what was your role?")
        fields = [
            packet.classify(field("eb63", "This role requires you to already be legally authorized "
                                  "to work in the countries listed", "yesno", True, ["Yes", "No"]),
                            ANSWERS, stub_match, RESUME),
            packet.classify(field("ea01", question, "textarea", True), ANSWERS, stub_match, RESUME),
            packet.classify(field("email", "Email", "email", True), ANSWERS, stub_match, RESUME),
        ]
        pk = {"company": "Acme", "role": "Product Manager Intern", "track": "pm", "ats": "ashby",
              "apply_url": "https://example.test/apply", "resume_pdf": RESUME, "submit": "claude",
              "state": "drafted", "schema_source": "ashby-graphql", "fields": fields}
        md = packet.render_md(pk, "acme", "job-1", ["sample note"])
        self.assertIn("## Needs you", md)
        self.assertIn("[eligibility] This role requires you to already be legally authorized", md)
        self.assertIn("## Free-response questions", md)
        self.assertIn(f"1. {question}", md)
        self.assertIn("sample note", md)
        self.assertIn("| mapped | avery.quinn@example.com |", md)

    def test_overwrite_refused_past_drafted_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "packet.json"
            path.write_text(json.dumps({"state": "verified"}), encoding="utf-8")
            with self.assertRaises(packet.PacketError):
                packet.check_overwrite(path, force=False)
            packet.check_overwrite(path, force=True)

    def test_overwrite_allowed_for_drafted(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "packet.json"
            path.write_text(json.dumps({"state": "drafted"}), encoding="utf-8")
            packet.check_overwrite(path, force=False)

    def test_track_from_tracker_row(self):
        self.assertEqual(packet.detect_track(Path("/nowhere"), {"track": "swe"}), "swe")
        self.assertEqual(packet.detect_track(Path("/nowhere"), {"track": "", "resume_variant": "pm-x"}), "pm")
        self.assertIsNone(packet.detect_track(Path("/nowhere"), {"resume_variant": "resumes/tailored/x.tex"}))

    def test_submit_rules(self):
        self.assertEqual(packet.detect_submit("ICF", ""), "user")
        self.assertEqual(packet.detect_submit("Acme", "You must submit this application yourself."), "user")
        self.assertEqual(packet.detect_submit("Acme", "Apply through the form below."), "claude")


class SchemaNormalizerTests(unittest.TestCase):
    def test_greenhouse_question_types(self):
        data = {"title": "PM Intern", "questions": [
            {"label": "First Name", "required": True, "fields": [{"name": "first_name", "type": "input_text"}]},
            {"label": "Resume/CV", "required": False, "fields": [
                {"name": "resume", "type": "input_file"}, {"name": "resume_text", "type": "textarea"}]},
            {"label": "Will you require sponsorship?", "required": True, "fields": [
                {"name": "question_1", "type": "multi_value_single_select",
                 "values": [{"label": "Yes", "value": 1}, {"label": "No", "value": 2}]}]},
            {"label": "Which languages?", "required": False, "fields": [
                {"name": "question_2", "type": "multi_value_multi_select",
                 "values": [{"label": "English", "value": 3}]}]},
        ]}
        out = ats_schema.normalize_greenhouse(data, "acme", 42)
        by_id = {f["id"]: f for f in out["fields"]}
        self.assertEqual(by_id["first_name"]["type"], "text")
        self.assertTrue(by_id["first_name"]["required"])
        self.assertEqual(by_id["resume"]["type"], "file")
        self.assertEqual(by_id["resume_text"]["type"], "textarea")
        self.assertEqual(by_id["question_1"]["type"], "combobox")
        self.assertEqual(by_id["question_1"]["options"], ["Yes", "No"])
        self.assertEqual(by_id["question_2"]["type"], "multicheck")
        self.assertIsNone(by_id["question_2"]["value"])
        self.assertEqual(out["schema_source"], "greenhouse-api")

    def test_ashby_types_and_ids(self):
        data = {"data": {"jobPosting": {"id": "x", "title": "PM Intern", "applicationForm": {"sections": [
            {"title": None, "fieldEntries": [
                {"id": "f_1", "field": {"path": "_systemfield_email", "title": "Email", "type": "Email"},
                 "isRequired": True},
                {"id": "f_2", "field": {"path": "_systemfield_resume", "title": "Resume", "type": "File"},
                 "isRequired": True},
                {"id": "f_3", "field": {"path": "uuid-bool", "title": "Enrolled?", "type": "Boolean"},
                 "isRequired": True},
                {"id": "f_4", "field": {"path": "uuid-sel", "title": "School", "type": "ValueSelect",
                 "selectableValues": [{"label": "Reed", "value": "Reed"}]}, "isRequired": False},
                {"id": "f_5", "field": {"path": "uuid-long", "title": "Tell us more", "type": "LongText"},
                 "isRequired": False},
            ]}]}}}}
        out = ats_schema.normalize_ashby(data, "1password", "x")
        by_id = {f["id"]: f for f in out["fields"]}
        self.assertEqual(by_id["_systemfield_email"]["type"], "email")
        self.assertEqual(by_id["_systemfield_resume"]["type"], "file")
        self.assertEqual(by_id["uuid-bool"]["type"], "yesno")
        self.assertEqual(by_id["uuid-bool"]["options"], ["Yes", "No"])
        self.assertEqual(by_id["uuid-sel"]["type"], "combobox")
        self.assertEqual(by_id["uuid-sel"]["options"], ["Reed"])
        self.assertEqual(by_id["uuid-long"]["type"], "textarea")
        self.assertTrue(all(f["value"] is None for f in out["fields"]))

    def test_ashby_error_raises(self):
        with self.assertRaises(ats_schema.SchemaError):
            ats_schema.normalize_ashby({"data": {"jobPosting": None}}, "x", "y")

    def test_lever_cards_standard_and_eeo(self):
        template = {"text": "Work Authorization", "fields": [
            {"type": "multiple-choice", "text": "Are you legally authorized to work?", "required": True,
             "options": [{"text": "Yes"}, {"text": "No"}]},
            {"type": "multiple-select", "text": "Languages", "required": False,
             "options": [{"text": "English"}, {"text": "Spanish"}]},
        ]}
        page = f"""
        <form>
        <input type="file" name="resume">
        <input type="text" name="name">
        <input type="email" name="email">
        <input type="text" name="urls[LinkedIn]">
        <input type="hidden" name="cards[abc][baseTemplate]" value='{json.dumps(template).replace("'", "&#39;")}'>
        <input type="radio" name="cards[abc][field0]" value="Yes" required>
        <input type="radio" name="cards[abc][field0]" value="No" required>
        <input type="checkbox" name="cards[abc][field1]" value="English">
        <input type="checkbox" name="cards[abc][field1]" value="Spanish">
        <select name="eeo[veteran]"><option value="">Select</option><option>I am a veteran</option>
        <option>I am not</option></select>
        <input type="hidden" name="accountId" value="zzz">
        </form>"""
        out = ats_schema.normalize_lever(page, "palantir", "job-9")
        by_id = {f["id"]: f for f in out["fields"]}
        self.assertEqual(by_id["resume"]["type"], "file")
        self.assertTrue(by_id["resume"]["required"])
        self.assertEqual(by_id["urls[LinkedIn]"]["type"], "url")
        self.assertEqual(by_id["cards[abc][field0]"]["type"], "yesno")
        self.assertTrue(by_id["cards[abc][field0]"]["required"])
        self.assertEqual(by_id["cards[abc][field0]"]["label"], "Are you legally authorized to work?")
        self.assertEqual(by_id["cards[abc][field1]"]["type"], "multicheck")
        self.assertEqual(by_id["cards[abc][field1]"]["options"], ["English", "Spanish"])
        self.assertEqual(by_id["eeo[veteran]"]["type"], "select")
        self.assertEqual(by_id["eeo[veteran]"]["options"], ["I am a veteran", "I am not"])
        self.assertNotIn("accountId", by_id)
        self.assertEqual(len(out["fields"]), len(by_id))


if __name__ == "__main__":
    unittest.main()
