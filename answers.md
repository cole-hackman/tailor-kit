# Application answers bank (fictional example candidate)

Form fields /fill can answer without asking, as `key = "value"` lines inside
```python fences. One line per field:

    key = "value"   # source · confidence: exact|ask · aliases: label words, other label words

`confidence: exact` is filled without asking; `confidence: ask` is never filled
and shows up in the packet for you. The source comment cites a master or
catalog.md; a value you supply yourself says so. Replace every value with yours.

## Identity and contact

```python
# Your first name / last name / full name.
first_name = "Avery"                               # masters, header · confidence: exact · aliases: first name, given name
last_name = "Quinn"                                # masters, header · confidence: exact · aliases: last name, family name, surname
full_name = "Avery Quinn"                          # masters, header · confidence: exact · aliases: full name, legal name, your name

# Email address.
email = "avery.quinn@example.com"                  # masters, header · confidence: exact · aliases: email address, e-mail address, contact email

# Phone number.
phone = "555-0142"                                 # masters, header · confidence: exact · aliases: phone number, mobile phone, mobile number

# Where do you currently live? (city, state)
location = "Portland, OR"                          # masters, header · confidence: exact · aliases: city state, city and state, location city state
city = "Portland"                                  # masters, header · confidence: exact · aliases: city, location city
state = "OR"                                       # masters, header · confidence: exact · aliases: state or province, state province
```

## Links

```python
website_url = "https://example.com/avery"                       # masters, header · confidence: exact · aliases: website, personal website, portfolio
linkedin_url = "https://linkedin.com/in/example-avery-quinn"    # masters, header · confidence: exact · aliases: linkedin profile, linkedin, linkedin url
github_url = "https://github.com/example-avery-quinn"           # masters, header · confidence: exact · aliases: github, github profile, github url
```

## Education

```python
school = "Example State University"                # masters, Education · confidence: exact · aliases: school, university, institution, school name, college
degree = "B.S."                                    # masters, Education · confidence: exact · aliases: degree, degree type, degree level
major = "Computer Science"                         # masters, Education · confidence: exact · aliases: major, discipline, field of study
gpa = "3.71"                                       # masters, Education; catalog §2 · confidence: exact · aliases: gpa, grade point average, cumulative gpa
graduation_date = "Jun. 2027"                      # masters, Education · confidence: exact · aliases: graduation date, expected graduation
```

## Eligibility (you answer these; never auto-filled)

```python
legally_authorized = ""                            # you fill in · confidence: ask · aliases: authorized to work, work authorization
requires_sponsorship = ""                          # you fill in · confidence: ask · aliases: require sponsorship, visa sponsorship
```
