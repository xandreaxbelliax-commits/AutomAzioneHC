ArcThumb 0.12.0
Source: https://github.com/citrussoda-com/ArcThumb/tree/v0.12.0
Tag commit: 197537f832d2b880b063bf41d1e9beb08888a365

The unmodified x64 arcthumb.dll was extracted from the official v0.12.0 Windows
installer (SHA-256 of upstream installer:
A7C8D9438BEC90AAB87BD67B7C77B4A93EA4CBF79BABAFE8462D3F912309147E). The extracted
DLL was compared byte-for-byte with the bundled copy.

DLL SHA-256:
C7BED8E30DCBC6A7FE8B8DC47C3B7CC445D4A6CC4CA792E523C7D1DC0A3C0865

ArcThumb is dual licensed under MIT OR Apache-2.0. The corresponding license
texts are included as LICENSE-MIT and LICENSE-APACHE.

Third-party components used by the bundled DLL:

* jxl-rs (the jxl and jxl-image-rs-integration crates), JPEG XL Project Authors,
  BSD 3-Clause. It is statically linked and enabled by ArcThumb's default `jxl`
  feature. The required BSD notice follows. License source:
  https://github.com/libjxl/jxl-rs/blob/main/LICENSE
* Roboto Bold subset, Copyright 2015 Google Inc., Apache-2.0. The glyph subset is
  embedded in the DLL. The Apache-2.0 text is included as LICENSE-APACHE.

## Direct Rust dependencies in the DLL

Versions come from the upstream `Cargo.lock` at the pinned commit above. Author
and license fields were read from each exact-version crates.io source archive.

| Crate | Version | Cargo author field | Declared license | Source repository |
|---|---:|---|---|---|
| `ab_glyph` | 0.2.32 | Alex Butler | Apache-2.0 | https://github.com/alexheretic/ab-glyph |
| `base64` | 0.23.1 | Marshall Pierce | MIT OR Apache-2.0 | https://github.com/marshallpierce/rust-base64 |
| `image` | 0.25.10 | The image-rs Developers | MIT OR Apache-2.0 | https://github.com/image-rs/image |
| `jpeg-decoder` | 0.3.2 | The image-rs Developers | MIT OR Apache-2.0 | https://github.com/image-rs/jpeg-decoder |
| `jxl-image-rs-integration` | 0.7.4 | Helmut Januschka | BSD-3-Clause | https://github.com/libjxl/jxl-rs |
| `mobi` | 0.8.0 | Wojciech Kępka | MIT | https://github.com/vv9k/mobi-rs |
| `quick-xml` | 0.42.0 | Not declared in Cargo.toml | MIT | https://github.com/tafia/quick-xml |
| `sevenz-rust` | 0.6.1 | Not declared in Cargo.toml | Apache-2.0 | https://github.com/dyz1990/sevenz-rust |
| `tar` | 0.4.46 | Alex Crichton | MIT OR Apache-2.0 | https://github.com/composefs/tar-rs |
| `unrar` | 0.5.8 | Danyel Bayraktar; vjoki | MIT OR Apache-2.0 | https://github.com/muja/unrar.rs |
| `windows` | 0.62.2 | Not declared in Cargo.toml | MIT OR Apache-2.0 | https://github.com/microsoft/windows-rs |
| `windows-core` | 0.62.2 | Not declared in Cargo.toml | MIT OR Apache-2.0 | https://github.com/microsoft/windows-rs |
| `winreg` | 0.56.0 | Igor Shaula | MIT | https://github.com/gentoo90/winreg-rs |
| `zip` | 8.6.0 | Mathijs van de Nes; Marli Frost; Ryan Levick; Chris Hennick | MIT | https://github.com/zip-rs/zip2 |

`slint` and `ureq` are used by the separate upstream `arcthumb-config.exe`;
`slint-build` and `embed-resource` are build dependencies, and
`i-slint-backend-testing`/`crc32fast` are development dependencies. They are not
runtime dependencies of the bundled DLL. The pinned workspace lockfile has 650
package entries across its targets and tools; the DLL's target-specific runtime
closure is 125 unique crates. The exact per-crate versions, Cargo authors,
SPDX declarations, source links, and license texts are in
`RUST-THIRD-PARTY-NOTICES.md` beside this file. Cargo tree licenses match the
exact-version crate metadata for all 125 entries. The screening found no
copyleft license expressions; this is a metadata/license-text review, not a
legal opinion or source-code audit.

jxl-rs BSD 3-Clause License

Copyright (c) the JPEG XL Project Authors. All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.
3. Neither the name of the copyright holder nor the names of its contributors
   may be used to endorse or promote products derived from this software
   without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

The bundled DLL is used by AutomAzioneHC's per-user .aahc thumbnail and file-badge
registration. ArcThumb's separate arcthumb-config.exe and its Slint GUI are not
included. The upstream third-party license inventory is at
https://github.com/citrussoda-com/ArcThumb/blob/develop/THIRD_PARTY_LICENSES.md.
The companion notice includes the target-specific 125-crate tree and the
vendor UnRAR license/acknowledgments. The UnRAR component is used for archive
reading/preview support; AutomAzioneHC does not create RAR archives or
reimplement RAR compression.
