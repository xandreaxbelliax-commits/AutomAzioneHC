# Licenze e attribuzioni dei crate UI Rust

Questo fascicolo appartiene alla variante sperimentale AutomAzioneHC Next. Copre i 14 crate del grafo Windows indicati in [DEPENDENCY_LICENSES.csv](../../../rust_ui_prototype/DEPENDENCY_LICENSES.csv) che non contengono il testo della licenza nel proprio archivio Cargo.

Le licenze qui sotto sono copie integrali dei file ufficiali upstream. Per i crate con licenza alternativa è stata scelta una delle opzioni dichiarate dal relativo manifest Cargo. L'attribuzione degli autori è riportata insieme ai pacchetti anche quando il file MIT o Apache upstream non contiene una riga di copyright.

## Pacchetti coperti

| Crate e versione | Licenza dichiarata | Testo selezionato | Autore o attribuzione da mantenere |
|---|---|---|---|
| accesskit 0.25.2 | MIT OR Apache-2.0 | ACCESSKIT-MIT.txt | The AccessKit contributors |
| clipboard-win 5.5.0 | BSL-1.0 | CLIPBOARD-WIN-BSL-1.0.txt | Douman |
| ecolor 0.38.0 | MIT OR Apache-2.0 | EGUI-MIT.txt | Emil Ernerfeldt; Andreas Reich |
| eframe 0.38.0 | MIT OR Apache-2.0 | EGUI-MIT.txt | Emil Ernerfeldt |
| egui 0.38.0 | MIT OR Apache-2.0 | EGUI-MIT.txt | Emil Ernerfeldt |
| egui-wgpu 0.38.0 | MIT OR Apache-2.0 | EGUI-MIT.txt | Nils Hasenbanck; embotech; Emil Ernerfeldt |
| egui-winit 0.38.0 | MIT OR Apache-2.0 | EGUI-MIT.txt | Emil Ernerfeldt |
| egui_glow 0.38.0 | MIT OR Apache-2.0 | EGUI-MIT.txt | Emil Ernerfeldt |
| emath 0.38.0 | MIT OR Apache-2.0 | EGUI-MIT.txt | Emil Ernerfeldt; Andreas Reich |
| epaint 0.38.0 | MIT OR Apache-2.0 | EGUI-MIT.txt | Emil Ernerfeldt |
| gl_generator 0.14.0 | Apache-2.0 | APACHE-2.0.txt | Brendan Zabarauskas; Corey Richardson; Arseny Kapoulkine |
| khronos_api 3.1.0 | Apache-2.0 | APACHE-2.0.txt | Brendan Zabarauskas; Corey Richardson; Arseny Kapoulkine; Pierre Krieger |
| profiling 1.0.18 | MIT OR Apache-2.0 | PROFILING-MIT.txt | Philip Degarmo and other contributors |
| spirv 0.4.0+sdk-1.4.341.0 | Apache-2.0 | APACHE-2.0.txt | Lei Zhang |

The epaint default-font package is separate from this list because its Cargo archive already contains its font notices. Those remain required and are recorded in DEPENDENCY_LICENSES.csv.

## Upstream source evidence

The hashes below are GitHub blob IDs for the exact source files fetched during this audit. For AccessKit, clipboard-win, gl-rs, profiling and rspirv, the upstream Cargo manifest file version matches the version resolved by this prototype. The egui license snapshot is from the 0.38.0 tag.

| Project/source | Evidence |
|---|---|
| AccessKit license | [LICENSE-MIT](https://github.com/AccessKit/accesskit/blob/main/LICENSE-MIT), blob 31aa79387f27e730e33d871925e152e35e428031. The [accesskit manifest](https://github.com/AccessKit/accesskit/blob/main/accesskit/Cargo.toml), blob d8f39ef635650d2b563c8d6397b08b776618950a, declares version 0.25.2 and inherits the workspace license. |
| clipboard-win license and version | [LICENSE](https://github.com/DoumanAsh/clipboard-win/blob/master/LICENSE), blob 36b7cd93cdfbac762f5be4c6ce276df2ea6305c2. The [Cargo.toml](https://github.com/DoumanAsh/clipboard-win/blob/master/Cargo.toml), blob 1838018b0357334a15971f3754f7209bc4beab23, declares version 5.5.0 and BSL-1.0. |
| egui family | [LICENSE-MIT at 0.38.0](https://github.com/emilk/egui/blob/0.38.0/LICENSE-MIT), blob 673ea5f0505d6fa65c6a2b6a753c93b8e19d11b9. |
| gl-rs | [LICENSE](https://github.com/rust-windowing/gl-rs/blob/master/LICENSE), blob d645695673349e3947e8e5ae42332d0ac3164cd7. The [gl_generator manifest](https://github.com/rust-windowing/gl-rs/blob/master/gl_generator/Cargo.toml), blob b90beca12d24a030aaacb3608c3e04147b464c2d, and [khronos_api manifest](https://github.com/rust-windowing/gl-rs/blob/master/khronos_api/Cargo.toml), blob 062ccb61b4bbab5e6a3e69a0dc37512a17d6954d, match versions 0.14.0 and 3.1.0. |
| profiling | [LICENSE-MIT](https://github.com/aclysma/profiling/blob/master/LICENSE-MIT), blob 6a84e059ad8b43e03c2b06bc2af4dc1d8442808d. The [profiling manifest](https://github.com/aclysma/profiling/blob/master/profiling/Cargo.toml), blob d8a13b57497805993346713439f83ca0d58edecf, declares version 1.0.18 and MIT OR Apache-2.0. |
| rspirv / spirv | [LICENSE](https://github.com/gfx-rs/rspirv/blob/master/LICENSE), blob d645695673349e3947e8e5ae42332d0ac3164cd7. The [spirv manifest](https://github.com/gfx-rs/rspirv/blob/master/spirv/Cargo.toml), blob 783faf638540a29108551f3930fbc77023f678de, matches version 0.4.0+sdk-1.4.341.0. |

## Remaining distribution gate

This closes the missing-license-text collection for the Rust crate archives in the Windows Cargo graph. It does not close the native wgpu DLL audit: the exact feature-resolved Windows dependency graph and the third-party components actually linked or bundled in that DLL still need verification. Do not use this file alone as evidence that a frozen binary or installer has a complete notice bundle.
