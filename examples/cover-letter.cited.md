At Acme Logistics I found that dispatchers re-entered every delivery exception by hand, so I built a Python service that parsed carrier status emails into tickets and cut manual entry for 4 of 6 carriers [CUR-AL-01].

I also wrote 140 pytest cases around that parser and ran them in GitHub Actions on every pull request [CUR-AL-03]. Example Co's focus on carrier data and reliable CI is the work I want to keep doing.
