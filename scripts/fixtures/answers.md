# Application answers bank

Canned answers for common application-form questions: the question as a
comment, then `key = value`, then where the value comes from. This is a
fictional example bank used by scripts/test_answers.py.

Only values that already exist in the two current masters
(`resumes/master/resume_swe.tex`, `resume_pm.tex`) or
`resumes/catalog.md` are filled. Every `""` marked **the candidate fills in** stays
blank until the candidate answers it; never guess one. Free-text answers (why this
company, accomplishments) follow the same rule as a resume bullet: they trace
to a `CUR-` ID in the catalog.

Each assignment's trailing comment ends with tags after its source. `confidence: exact` means the value is copied from a master or `catalog.md`, or the candidate stated it in session, and the packet may fill it without asking. `confidence: ask` means it is never filled: the candidate must answer it, it is blank, or it has no master, catalog or session source. Street address, ZIP, pronouns and EEO values live in git-ignored `applications/private/answers.local.md`, same format, and override the blanks here on this Mac only. `aliases` are lowercase form-label phrases that `scripts/answers.py` matches (commas separate aliases). A line with no tag is `ask` unless its source cites a master or catalog.md. The `*_url` keys are the same values with `https://` added.

## Identity and contact

```python
# Your first name / last name / full name.
first_name = "Avery"                                # masters, header · confidence: exact · aliases: first name, given name
last_name = "Quinn"                              # masters, header · confidence: exact · aliases: last name, family name, surname
full_name = "Avery Quinn"                         # masters, header · confidence: exact · aliases: full name, legal name, your name

# Email address. Use this one, not a .edu address.
email = "avery.quinn@example.com"                 # masters, header · confidence: exact · aliases: email address, e-mail address, contact email

# Phone number.
phone = "555-0142"                             # masters, header · confidence: exact · aliases: phone number, mobile phone, mobile number

# Where do you currently live? (city, state)
location = "Portland, OR"                           # masters, header (resume address; "where you are now" forms use current_location_now) · confidence: exact · aliases: city state, city and state, location city state
city = "Portland"                                   # masters, header · confidence: exact · aliases: city, location city
state = "OR"                                       # masters, header · confidence: exact · aliases: state or province, state province
```

## Links

```python
# Personal website / portfolio.
website = "example.com/avery"                        # masters, header · confidence: exact · aliases: website, personal website, portfolio, portfolio website

# LinkedIn profile URL.
linkedin = "linkedin.com/in/example-avery-quinn"           # masters, header · confidence: exact · aliases: linkedin profile, linkedin

# GitHub profile URL.
github = "github.com/example-avery-quinn"                 # masters, header · confidence: exact · aliases: github, github profile

# Full https:// forms for URL fields, derived from the three values above (the base key is named in the source).
linkedin_url = "https://linkedin.com/in/example-avery-quinn"   # derived from linkedin; masters, header · confidence: exact · aliases: linkedin url, linkedin profile url, full linkedin url
github_url = "https://github.com/example-avery-quinn"         # derived from github; masters, header · confidence: exact · aliases: github url, github profile url, full github url
website_url = "https://example.com/avery"                # derived from website; masters, header · confidence: exact · aliases: website url, personal website url, portfolio url, full website url
```

## Education

```python
# School / university name.
school = "Example State University"   # masters, Education · confidence: exact · aliases: school, university, institution, school name, college
school_location = "Portland, OR"            # masters, Education · confidence: exact · aliases: school location, campus location

# Degree type and major.
degree = "B.S."                                    # masters, Education · confidence: exact · aliases: degree, degree type, degree level
major = "Computer Science"                         # masters, Education · confidence: exact · aliases: major, discipline, field of study, area of study

# Concentration / specialization.
concentration = ""          # the candidate fills in · confidence: exact · aliases: concentration, specialization

# Undergraduate GPA on a 4.0 scale.
gpa = "3.71"                                      # masters, Education · confidence: exact · aliases: gpa, grade point average, cumulative gpa

# Degree start date.
education_start = "Sep. 2023"                      # masters, Education · confidence: exact · aliases: education start date, degree start date

# Expected graduation date.
graduation_date = "Jun 2027"                       # masters, Education · confidence: exact · aliases: graduation date, expected graduation

# Expected graduation month, split from graduation_date.
graduation_month = "Jun"                           # masters, Education (Sep. 2023 -- Jun. 2027) · confidence: exact · aliases: graduation month, expected graduation month

# Expected graduation year, split from graduation_date.
graduation_year = "2027"                           # masters, Education (Sep. 2023 -- Jun. 2027) · confidence: exact · aliases: graduation year, expected graduation year

# Enrollment status (e.g. "Now attending", "Rising senior"). the candidate fills in; the class-standing label is not in the catalog.
enrollment_status = "Enrolled"   # the candidate, in session, 2026-11-05 · confidence: exact · aliases: enrollment status, class standing, year in school

# Are you currently enrolled in a degree program? "Yes" or "No". the candidate fills in.
currently_enrolled = "Yes"   # the candidate, in session, 2026-11-05 · confidence: exact · aliases: currently enrolled, currently a student, enrolled in school

# Relevant coursework.
coursework = "Data Structures, Databases, Operating Systems, Software Engineering"   # masters, Education (the Coursework item) · confidence: exact · aliases: relevant coursework, coursework
```

## Work authorization and eligibility

These decide eligibility vetoes in `jobs/shortlist.md`. The catalog records none of them.

```python
# Are you legally authorized to work in the United States? "Yes" or "No".
legally_authorized = "Yes"   # the candidate, in session, 2026-11-05 · confidence: exact · aliases: legally authorized, authorized to work, eligible to work, work authorization

# Will you now or in the future require visa sponsorship (including OPT/CPT)? "Yes" or "No".
require_sponsorship = "No"   # the candidate, in session, 2026-11-05 · confidence: exact · aliases: require sponsorship, visa sponsorship, need sponsorship, employment visa sponsorship

# Citizenship / export-control status (ITAR asks: U.S. citizen or national, lawful permanent resident, refugee, asylee, or other).
us_citizenship_status = "U.S. citizen"   # the candidate, in session, 2026-11-05 · confidence: exact · aliases: citizenship status, u.s. citizen, citizenship

# Do you hold dual citizenship?
dual_citizenship = "No"   # the candidate, in session, 2026-11-05 · confidence: exact · aliases: dual citizenship, dual citizen

# Are you willing to relocate for the internship?
willing_to_relocate = "Yes"   # the candidate, in session, 2026-11-05 · confidence: exact · aliases: willing to relocate, open to relocation, relocate
```

## Availability

```python
# Earliest internship start date (month/day/year or "May 2027" / "June 2027").
internship_start_date = "05/24/2027"   # example: the Monday after spring finals; the candidate, 2026-11-05 · confidence: exact · aliases: internship start date, available start date, earliest start date, start date

# Latest internship end date.
internship_end_date = "08/20/2027"   # example: confirm per employer; the candidate, 2026-11-05 · confidence: exact · aliases: internship end date, latest end date, end date

# Can you work full-time (40 hrs/week) on-site for 12 consecutive weeks? "Yes" or "No".
full_time_12_weeks = "Yes"   # the candidate, in session, 2026-11-05 · confidence: exact · aliases: full time 12 weeks, full time for 12 consecutive weeks, 12 consecutive weeks

# Other terms. Example: open to spring internships and co-ops (Jan–Apr/May), full time,
# on-site anywhere in the US. The May–August window above is the summer default, not a limit.
open_to_spring_term = "Yes"                           # the candidate, 2026-10-08 · confidence: ask · aliases: spring term, spring internship, spring co-op
```

## Headline and summary fields — set per application

```python
# The posting's exact title, copied verbatim (e.g. "Associate Product Manager Intern, Summer 2027").
# Goes in any headline, summary or "desired position" form field, and is the <Role> in the
# role folder's name (the sent PDF itself is always "Avery_Quinn_Resume.pdf"). It is never a title on the resume body
# itself: the only title there is one each entry actually held (catalog §3.1). Set it from the
# posting; never from memory.
target_title = ""                                  # per posting; from the posting's title line · confidence: ask · aliases: job title, desired position, position applied for, role title
```

## Compensation and sourcing — the candidate fills in

```python
# Desired salary / hourly rate. Numbers only on forms that require it.
desired_compensation = ""   # the candidate, 2026-11-05: ask each time · confidence: ask · aliases: desired salary, desired compensation, expected salary, salary expectations, hourly rate

# How did you hear about this job? Varies by posting; set per application.
how_did_you_hear = "Job Board"                              # the candidate fills in · confidence: ask · aliases: how did you hear about us, how did you hear about this job, referral source, source
```

## Form fields seen in the postings (not in the catalog)

```python
# SAT / ACT score, or "Did not take".
sat_score = "Did not take"   # the candidate, in session, 2026-11-05 · confidence: exact · aliases: sat score, sat
act_score = "Did not take"   # the candidate, in session, 2026-11-05 · confidence: exact · aliases: act score, act

# Years of experience per language (some forms ask for C, C++, C#, Java, JavaScript, Python).
# Not in the catalog as durations.
language_experience = "2"   # the candidate, in session, 2026-11-05: 2 years for each of C, C++, C#, Java, JavaScript, Python · confidence: exact · aliases: language experience
```

## Eligibility and background

```python
# Are you 18 years of age or older? "Yes" or "No".
over_18 = "Yes"   # the candidate, in session, 2026-11-05 · confidence: exact · aliases: over 18, 18 or older, at least 18, 18 years of age

# Are you a former employee of this company? "Yes" or "No".
former_employee = ""                               # the candidate fills in · confidence: ask · aliases: former employee, previously employed, previously worked here

# Do you consent to a background check? "Yes" or "No".
background_check_consent = "Yes"   # the candidate, in session, 2026-11-05 · confidence: exact · aliases: background check, consent to background check, background check consent
```

## Address

```python
# Street address (house number and street). The masters and catalog give city and state only.
street_address = ""   # held in applications/private/answers.local.md, git-ignored · confidence: ask · aliases: street address, street address line 1, street

# ZIP / postal code. The masters and catalog have no ZIP.
zip_code = ""   # held in applications/private/answers.local.md, git-ignored · confidence: ask · aliases: zip code, postal code, zip

# Country of residence. No master or catalog line names a country.
country = "United States"   # the candidate, in session, 2026-11-05 · confidence: exact · aliases: country, country of residence

# Where are you located right now? The resume header's city is not this answer until the candidate sets the current-location rule.
current_location_now = "United States"   # the candidate, in session, 2026-11-05 · confidence: exact · aliases: current location, where do you currently live, current city, where are you located, current residence
```

## Pronouns and EEO (voluntary self-identification)

```python
# Pronouns (e.g. "he/him"). the candidate fills in.
pronouns = ""   # held in applications/private/answers.local.md, git-ignored · confidence: ask · aliases: pronouns, preferred pronouns

# Gender identity. the candidate fills in: a value or "decline".
gender = ""   # held in applications/private/answers.local.md, git-ignored · confidence: ask · aliases: gender, gender identity

# Race / ethnicity. the candidate fills in: a value or "decline".
race_ethnicity = ""   # held in applications/private/answers.local.md, git-ignored · confidence: ask · aliases: race, ethnicity, race ethnicity, race and ethnicity

# Hispanic or Latino. the candidate fills in: "Yes", "No" or "decline".
hispanic_latino = ""   # held in applications/private/answers.local.md, git-ignored · confidence: ask · aliases: hispanic or latino, hispanic latino, hispanic

# Transgender status. the candidate fills in: "Yes", "No" or "decline".
transgender = ""   # held in applications/private/answers.local.md, git-ignored · confidence: ask · aliases: transgender, transgender status

# Sexual orientation. the candidate fills in, or "decline".
sexual_orientation = ""   # held in applications/private/answers.local.md, git-ignored · confidence: ask · aliases: sexual orientation, lgbtq

# Disability status. the candidate fills in, or "decline".
disability_status = ""   # held in applications/private/answers.local.md, git-ignored · confidence: ask · aliases: disability status, disability

# Veteran status. the candidate fills in, or "decline".
veteran_status = ""   # held in applications/private/answers.local.md, git-ignored · confidence: ask · aliases: veteran status, protected veteran, veteran
```
