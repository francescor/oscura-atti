# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html). The release workflow publishes the
section of each version as the notes of its GitHub release.

## [Unreleased]

## [0.1.4] - 2026-11-29

### Fixed
- An address kept as an office (a company's seat) that is also a private person's domicile in the same
  document (a director with domicile at the company seat) is now redacted everywhere: before, it stayed where
  printed as the seat and the copy ended in `review`. Found on a real business register extract.

## [0.1.3] - 2026-11-29

Recommended to anyone who redacts marriage banns, forms with values in columns or business register
extracts ("visura camerale"): with earlier versions names, birth data and domiciles could stay readable.

### Fixed
- Forms with two people side by side (marriage banns: groom and bride), where the text layer reads
  "nato in nata in Place (TV) Place (PD) Il 01-02-1990 Il 03-04-1992": names, places and dates of birth,
  the municipality of the birth record and the residences were left readable. Found on a real act.
- Business register extracts ("visura camerale"): "Sindaco", "Consigliere", "Presidente" of a company
  kept the officer's name readable as if it were a public role, and their domicile was kept as an office
  address. A company office next to a record with birth data or tax code is no longer a public role, and an
  address in the same record as birth data or a tax code is personal even when the name stays readable.
- A value redacted once (address, birth data, phone) is now redacted wherever it is written the same
  way; before, the same address printed elsewhere stayed and the copy ended in `review`.
- A bare town (no house number, no date) found again in the copy is no longer reported as a leak: it is
  also the name of the municipality in the header.
- Scans: an IBAN with a character glued in front by OCR ("IBAN 1IT60...") was not recognised.
- Place names such as "Castel d'Esempio" were cut at the apostrophe.

## [0.1.2] - 2026-11-29

Recommended to anyone who redacts text files (`.txt`, `.csv`, `.xml`, `.html`, `.json`, `.md`). PDF, office
documents and images are not affected.

### Fixed
- Text input (`.txt`, `.csv`, `.xml`, `.html`, `.json`, `.md`): pages with many long lines came out empty,
  without an error. Long lines are now wrapped before the page is filled, without cutting values such
  as tax codes and phone numbers where a space or a separator allows it.
- Text input: characters outside Latin-1 (`€`, curly quotes, dashes, names such as `Łukasz`, Greek, Cyrillic)
  came out as `?`; the text is now typeset with an embedded Unicode font. Invisible characters
  (zero-width spaces, soft hyphens...) are removed and special spaces made plain, so they cannot hide a
  value from the recognizers.
- Text input: files that are not UTF-8 (Windows-1252 / ISO-8859-1, as many CSV exports, and UTF-16) lost
  their accented letters, and names with accents could stay partly readable in the redacted copy. The
  encoding is now detected. **Check again the redacted copies of such files made with earlier versions.**

## [0.1.1] - 2026-11-28

### Added
- Python package on PyPI: `pip install oscura-atti`, or `uvx oscura-atti mcp` without installing it.
  Published with Trusted Publishing and PEP 740 attestations.
- Entry in the official MCP Registry (`io.github.francescor/oscura-atti`) with both the PyPI package
  and the container image, updated automatically on every release.
- Container image for `linux/arm64` too (Apple Silicon, ARM servers).
- Release images signed with cosign (keyless), with SBOM and build provenance; how to verify them is in
  the README.
- `SECURITY.md`, `CONTRIBUTING.md`, `CITATION.cff`, issue forms that refuse real documents, a
  pull-request checklist.
- Tests on Python 3.11, 3.12, 3.13 and 3.14; a CI check that the version is the same everywhere;
  OpenSSF Scorecard; Dependabot for Python, GitHub Actions and the Docker base image.

### Fixed
- Python 3.11: `oscura-atti sample` and the benchmark failed with a `SyntaxError`, because the
  generator of invented documents used an f-string syntax that exists only from Python 3.12.
  Redaction itself was not affected. Found by the new test matrix.

### Changed
- The MCP SDK is now a core dependency, so `uvx oscura-atti mcp` works out of the box. The `mcp`
  extra is kept as an empty alias: `pip install "oscura-atti[mcp]"` still works.
- README: says up front that redaction is local and rule-based and that it is an MCP server;
  Claude Code setup with `OSCURA_ATTI_DIR`.
- GitHub Actions pinned to commit SHAs; the image workflow is now `publish.yml`.

## [0.1.0] - 2026-11-28

First public release: redaction of personal data in PDF, signed `.p7m`, office documents, images and
text with consistent labels; OCR for scanned pages; verification of the output; `review` outcome
for documents that need a human decision; CLI, Python library, MCP server (stdio and Streamable
HTTP) and container image.

[Unreleased]: https://github.com/francescor/oscura-atti/compare/v0.1.4...HEAD
[0.1.4]: https://github.com/francescor/oscura-atti/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/francescor/oscura-atti/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/francescor/oscura-atti/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/francescor/oscura-atti/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/francescor/oscura-atti/releases/tag/v0.1.0
