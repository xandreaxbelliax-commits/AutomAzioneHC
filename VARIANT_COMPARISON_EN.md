# AutomAzioneHC 0.1.17 test candidate

[Italiano](VARIANT_COMPARISON.md) · [English](VARIANT_COMPARISON_EN.md)

This repository contains the dedicated AutomAzioneHC release variant. It is separate from the private game repository and does not contain its project files.

## Included features

- The interface is available in 11 languages, selectable during setup or from the **Language** menu. The choice is saved per Windows user. The guide and shortcuts are localized; Arabic and Urdu text uses right alignment.
- The README, user guide, installation instructions, changelog, component inventory and support information are available in Italian and English.

- Editable `.aahc` projects preserve selections beyond the canvas; **Move Selected Pixels** moves pixels without clipping them at the canvas edge.
- Version 0.1.12 added a notice to image generation and structural editing: generative AI features have not yet been thoroughly tested and may have issues.
- Version 0.1.13 added the purple **☕ Donate** action with a large PayPal QR code, clickable link and payment button.
- **External Components** provides explicit installation and removal of optional models and engines.

## Verification notes

- The 0.1.17 Windows test installer was built with NSIS 3.13, and all 369 automated tests passed.
- This candidate was not installed on a clean Windows profile. Generative features and every component installation/inference path were not tested end to end; it still needs your test before publication.
- Candidate 0.1.17 remains unpublished until the manual check is complete.
- AI models are not bundled; the application shows their sources and downloads them only when requested.

See [the user guide](GUIDE_EN.md) and [the third-party component inventory](THIRD_PARTY_COMPONENTS_EN.md).
