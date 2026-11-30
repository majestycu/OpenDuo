# This fork (majestycu/OpenDuo)

A personal fork of [Andy1210/OpenDuo](https://github.com/Andy1210/OpenDuo)
with a phone-like shell and compositor tweaks (see CHANGELOG.md, "Changed in
this fork"). Phones that use it take their OpenDuo updates from this fork,
never directly from upstream: upstream's changes come in only after they have
been read here.

## Where phones get updates

`/etc/apt/sources.list.d/openduo.sources` on the phone names
`https://majestycu.github.io/OpenDuo/apt`: this repository's `gh-pages`
branch, served by GitHub Pages. Debian's own repositories stay for the base
system.

Today `gh-pages` is upstream's apt repository as it was at fork time
(upstream-signed, so the phone's existing keyring checks it). The fork's own
`openduo-duo-shell` and `openduo-duo-wc` builds are installed by hand and
held (`apt-mark hold`) until the fork publishes signed packages of its own
(below).

## Taking upstream's changes (reviewed first)

```sh
git fetch upstream
git log --oneline main..upstream/main          # what is new
git diff main...upstream/main -- <paths>       # read it
git merge upstream/main                         # only after reading; fix conflicts
```

Upstream's packages, the same way, while `gh-pages` is still upstream-signed:

```sh
git fetch upstream gh-pages
git diff --stat origin/gh-pages upstream/gh-pages   # which packages changed
# read the matching source changes on upstream/main first, then:
git push origin upstream/gh-pages:gh-pages          # phones see it on their next update
```

## Next: the fork's own signed packages

1. A signing key of the fork's own (`packaging/signing/new-key.sh DIR`). The
   primary key stays offline with the owner; the signing subkey goes into the
   `release` environment's `OPENDUO_SIGNING_KEY` secret.
2. The new public key into `packaging/keyring/`, and an
   `openduo-archive-keyring` package that trusts both keys during the
   change-over.
3. `release.yml` (or a lighter workflow building only the changed packages)
   publishes into `gh-pages`, signed with the fork's key, with versions above
   upstream's.
4. On the phone: install the new keyring, then `apt-mark unhold
   openduo-duo-shell openduo-duo-wc` and update.
