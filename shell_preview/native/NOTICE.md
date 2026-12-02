ArcThumb 0.12.0, https://github.com/citrussoda-com/ArcThumb/tree/v0.12.0

The unmodified x64 arcthumb.dll was extracted from the official v0.12.0
Windows installer. The official release lists installer SHA-256
A7C8D9438BEC90AAB87BD67B7C77B4A93EA4CBF79BABAFE8462D3F912309147E; the v0.12.0
tag points to commit 197537f832d2b880b063bf41d1e9beb08888a365. The extracted DLL
was compared byte-for-byte with the bundled copy. Dual licensed under MIT or
Apache-2.0; both licenses are included here. Source code is available at the URL
above.

DLL SHA-256: C7BED8E30DCBC6A7FE8B8DC47C3B7CC445D4A6CC4CA792E523C7D1DC0A3C0865

Scontorno Studio associates this component only with .scontorno.
It reads the embedded thumbnail.png, created by project_preview.py.
Windows supplies the feather as an application overlay in the lower-right corner.
Projects without thumbnail.png must be saved again for a complete composite.
Windows process isolation remains enabled.
