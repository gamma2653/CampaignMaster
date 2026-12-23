# Changesets

A change that users would notice comes with a file in this folder that says what it is. Make one with
`npm run changeset`, or write it by hand under any name ending in `.md`:

```markdown
---
"campaign-master": minor
---

What changed, for the people who use it.
```

`patch` is for fixes, `minor` for new features and `major` for changes that break something. The release
workflow gathers the waiting files into a version pull request; merging that one makes the release.
