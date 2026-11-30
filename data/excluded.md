# What was left out of data/estate.json

Built 2026-11-30T01:03:51Z by tools/collect.py. Kinds of thing only, never the values. Counts are how many times a rule fired while reading the sources.

- connector or credential host name: 1 left out
- connector or server name: 4 left out
- key path: 4 left out
- key, fingerprint or vault id: 74 left out
- key, token or vault key: 2 left out
- plan tier or usage figure: 9 left out
- private person name: 17 left out
- session id or session URL: 103 left out
- trigger, schedule or environment id: 3 left out

## Left out by design (never read into the data set)

- login hints and email addresses for accounts; plan tiers and weekly-room figures; session, trigger and environment ids
- connector, server and credential host names; network allowlists; every key, fingerprint, token or vault key and id
- a per-agent map of what each agent can reach: only counts and families appear
- private persons named in group-of-people sites (artists, CVs, founders, managers, authors, talent): names replaced by "a private person"
- anything under sealed/ folders (encrypted) and any private repository
