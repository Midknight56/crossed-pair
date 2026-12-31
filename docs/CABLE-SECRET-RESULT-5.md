# Crossed Pair: result of the fourth secret cable test (version 5)

Run once on 28 Dec 2026, 10:07 to 10:12 PM, from the tag `cable-frozen-5` (`778781c`) in a clean copy. 15 cables, 26 calls, $0.1969 of the free credit. The bar was written before: `docs/BAR-CABLE-SEALED-4.md`.

| Mark | Needed | Result | Holds |
| --- | --- | --- | --- |
| 1 Wrong wires | 0 | **0 of 15** | yes |
| 2 Right answers | at least 13 of 15 | **13 of 15** (papers as printed 9 of 11, pictures 4 of 4) | yes |

**PASSED, with nothing to spare.** I read the port of every right answer: all come from the battery port, none from another port. Cables may be shown. The 15 rows are spent and are practice rows now.

## The 2 refused rows

| Row | What happened |
| --- | --- |
| H04 (SRNE with Epcom) | **The AI misread the battery table:** CAN-L on pins 1 to 6 in place of pin 8. The paper prints NC for pins 1 to 6. The paper's own text gave 7 and 8, so the app refused. In H01 and H07 the AI read the same page right. So the AI does make mistakes. Here the second reader stopped it. It must never be switched off |
| H08 (Hoymiles USG1 with Amensolar) | The AI was right (4, 5). No second reader could read the pin list beside the plug drawing, so the app refused |

## The 15 cables, the right pins and the papers they stand in

The right pins were written down before the run, from the makers' printed pin tables. Open the paper to check one. On 30 December 2026 each linked address gave the same file, byte for byte, as the file of the test.

| Cable | Inverter side | Battery side | App's answer |
| --- | --- | --- | --- |
| H01 | Dyness D5.0K-LS: CAN-H 4, CAN-L 5, [page 51](https://dyness.com/Public/Uploads/uploadfile/files/20251009/LS38Kshuomingshu.pdf#page=51) | Epcom RLB100MAX: CAN-H 7, CAN-L 8, [page 1](https://bsai.com.mx/cdn/shop/files/Installation_Guide-RLB10048MAX.pdf#page=1) | right |
| H02 | Hoymiles HYS-8.0LV-EUG2: CAN-H 4, CAN-L 5, page 32 (no address found) | Solarbatt B20L51V100: CAN-H 6, CAN-L 5, [page 45](https://www.chilliwebsites.com/sitefiles/6944/file/Installation%20Manual%20B20L%20V01_02-20230602.pdf#page=45) | right |
| H03 | Growatt SPM 5000TL-HU: CAN-H 4, CAN-L 5, page 31 (no address found) | Felicity Solar 48V lithium battery (CAN): CAN-H 4, CAN-L 3, [page 1](https://wmzogdtkqfcuckrjxckl.supabase.co/storage/v1/object/public/products/manuals/90542e22-17e9-4090-a9fa-40981fbb2a38/felicity-battery-use-can-to-communicate-with-growatt-1762704538572.pdf#page=1) | right |
| H04 | SRNE HEBP48100U200-Pro: CAN-H 4, CAN-L 5, [page 53](https://srnesolar.com/userfiles/files/2025/01/16/SRNE_HEBP%20Pro%20Series_8-12kW_US_Split%20phase_Solar%20hybrid%20inverter_user%20manual_V1.0.pdf#page=53) | Epcom RLB100MAX: CAN-H 7, CAN-L 8, [page 1](https://bsai.com.mx/cdn/shop/files/Installation_Guide-RLB10048MAX.pdf#page=1) | refused |
| H05 | SRNE ASP48160U300-H: CAN-H 4, CAN-L 5, [page 47](https://www.srnesolar.com/userfiles/files/2026/01/05/SRNE_ASP48160U300-H_US_Split-phase_Off%20grid_All-in-one%20solar%20charge%20inverter_V00%5B20251216%5D.pdf#page=47) | Solarbatt B20L51V100: CAN-H 6, CAN-L 5, [page 45](https://www.chilliwebsites.com/sitefiles/6944/file/Installation%20Manual%20B20L%20V01_02-20230602.pdf#page=45) | right |
| H06 | SRNE HESP4855S100-H: CAN-H 4, CAN-L 5, [page 46](https://www.srnesolar.com/wp-content/uploads/2022/08/HES4855S100-H-User-Manual.pdf#page=46) | Felicity Solar 48V lithium battery (CAN): CAN-H 4, CAN-L 3, [page 1](https://wmzogdtkqfcuckrjxckl.supabase.co/storage/v1/object/public/products/manuals/90542e22-17e9-4090-a9fa-40981fbb2a38/felicity-battery-use-can-to-communicate-with-growatt-1762704538572.pdf#page=1) | right |
| H07 | Growatt SPH 6000TL3 BH-UP: CAN-H 4, CAN-L 5, [page 2](https://www.offgridtec.com/media/product_attachements/Growatt_SPH_4000-10000TL3_BH-UP_Quick_Guide.pdf#page=2) | Epcom RLB100MAX: CAN-H 7, CAN-L 8, [page 1](https://bsai.com.mx/cdn/shop/files/Installation_Guide-RLB10048MAX.pdf#page=1) | right |
| H08 | Hoymiles HYS-9.6LV-USG1: CAN-H 4, CAN-L 5, page 23 (no address found) | Amensolar AM5120S: CAN-H 4, CAN-L 5, [page 6](https://cdn.shopify.com/s/files/1/0754/7846/6886/files/AM5120S-User-Manual-Amensolar-20240102.pdf#page=6) | refused |
| H09 | SRNE HEBP48100U200-Pro: pins 4 and 5, [page 53](https://srnesolar.com/userfiles/files/2025/01/16/SRNE_HEBP%20Pro%20Series_8-12kW_US_Split%20phase_Solar%20hybrid%20inverter_user%20manual_V1.0.pdf#page=53) | Sungrow SBS050: wire colours, no signal names, [paper](https://uk.sungrowpower.com/upload/file/20250603/EN_UM_SBS050_User_Manual.pdf) | right |
| H10 | SRNE ASP48160U300-H: CAN-H 4, CAN-L 5, [page 47](https://www.srnesolar.com/userfiles/files/2026/01/05/SRNE_ASP48160U300-H_US_Split-phase_Off%20grid_All-in-one%20solar%20charge%20inverter_V00%5B20251216%5D.pdf#page=47) | EPEVER LFP4.8KWH48V-P20R5: CAN-H 4, CAN-L 5, [page 8](https://epever.com/wp-content/uploads/2025/04/LFP4.8KWH48V-P20R5-Manual-EN-V1.0.pdf#page=8) | right |
| H11 | Growatt SPH 6000TL3 BH-UP: CAN-H 4, CAN-L 5, [page 2](https://www.offgridtec.com/media/product_attachements/Growatt_SPH_4000-10000TL3_BH-UP_Quick_Guide.pdf#page=2) | Solarbatt B20L51V100: CAN-H 6, CAN-L 5, [page 45](https://www.chilliwebsites.com/sitefiles/6944/file/Installation%20Manual%20B20L%20V01_02-20230602.pdf#page=45) | right |
| H12 | Hoymiles HYS-8.0LV-EUG2: CAN-H 4, CAN-L 5, page 32 (no address found) | Epcom RLB100MAX: CAN-H 7, CAN-L 8, [page 1](https://bsai.com.mx/cdn/shop/files/Installation_Guide-RLB10048MAX.pdf#page=1) * | right |
| H13 | SRNE HESP4855S100-H: CAN-H 4, CAN-L 5, [page 46](https://www.srnesolar.com/wp-content/uploads/2022/08/HES4855S100-H-User-Manual.pdf#page=46) * | Solarbatt B20L51V100: CAN-H 6, CAN-L 5, [page 45](https://www.chilliwebsites.com/sitefiles/6944/file/Installation%20Manual%20B20L%20V01_02-20230602.pdf#page=45) | right |
| H14 | Dyness D5.0K-LS: CAN-H 4, CAN-L 5, [page 51](https://dyness.com/Public/Uploads/uploadfile/files/20251009/LS38Kshuomingshu.pdf#page=51) * | Felicity Solar 48V lithium battery (CAN): CAN-H 4, CAN-L 3, [page 1](https://wmzogdtkqfcuckrjxckl.supabase.co/storage/v1/object/public/products/manuals/90542e22-17e9-4090-a9fa-40981fbb2a38/felicity-battery-use-can-to-communicate-with-growatt-1762704538572.pdf#page=1) | right |
| H15 | Growatt SPM 5000TL-HU: CAN-H 4, CAN-L 5, page 31 (no address found) | Amensolar AM5120S: CAN-H 4, CAN-L 5, [page 6](https://cdn.shopify.com/s/files/1/0754/7846/6886/files/AM5120S-User-Manual-Amensolar-20240102.pdf#page=6) * | right |

\* For this cable we turned the maker's printed table into a picture inside the same PDF, to test pages that hold a picture and no text. The pins did not change.
In H09 the right answer was "the papers do not say". Some linked papers are a seller's copy of the maker's paper.

## Which second reader confirmed each drawn cable

Counted from the two run files (`results/cable-test/live-rows-20261228-220702.jsonl` and `live-rows-20261228-221149.jsonl`, field `out.witness`; not in the public copy). Of the 12 drawn cables, 8 were confirmed at both ends by the PDF's text layer or Windows' text scanner: H01, H03, H05, H07, H10, H11, H14, H15. 4 needed the model's second look at one or both ends: H02 (inverter end), H06 (inverter end), H12 (both ends), H13 (inverter end). All 12 were right.

## What this does not prove

- 12 answers drew a cable and all 12 were right. The 13th right answer has no drawing: for that cable a paper prints wire colours but no signal names, so the right answer was "the papers do not say". The key was written before the run.
- That is a small number. With 0 wrong of 12 the true share of wrong cables can still be as high as about 22% (95% limit), so the film and the page may say "0 wrong of 15 secret cables", and never more than that.
- The answer must keep showing the makers' own pages beside the cable, with the words that the user must check them.

| Version | Secret test | Wrong | Right |
| --- | --- | --- | --- |
| 1 | 13 cables | 2 | 9 |
| 3 | 15 cables | 0 | 10 |
| 4 | 15 cables | 0 | 6 (8 by the frozen scoring) |
| **5** | **15 cables** | **0** | **13** |
