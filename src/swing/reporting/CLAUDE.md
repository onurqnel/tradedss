# Reporting constraints

- Rendering reads no clock, random value or environment: the same report renders to the same bytes.
- Tag and class names are constants; no `src` or `href`. A note is escaped preformatted text, never
  markdown.
- `preview.py` is the only module here that listens on a socket: loopback only, a complete set only,
  else the placeholder.
