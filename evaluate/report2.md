# 评测统计报告

## 完整对局

![完整对局指标分布与胜负构成](report_metrics2.png)

### 总览（IQR 内均值）

| 组别 | 局数 | HOF | PCOF | LLCOC | HLCOC | RTRA | WR | 胜 / 负 / 平 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NPC | 20 | 99.519 | 81.018 | 98.843 | 0.000 | 43.715 | 100.00% | 20 / 0 / 0 |
| 人类 | 17 | 99.697 | 64.949 | 83.590 | 0.000 | 90.411 | 100.00% | 17 / 0 / 0 |
| Pi + Deepseek V4.1 Flash 1017(opencode-go,high) | 12 | 66.469 | 49.135 | 39.895 | 44.530 | 55.857 | 100.00% | 12 / 0 / 0 |
| DSH Headless + Deepseek V4.1 Flash 1017(opencode-go,high) | 12 | 75.562 | 56.355 | 40.382 | 41.767 | 52.011 | 91.67% | 11 / 1 / 0 |
| Opencodev2 + Deepseek V4.1 Flash 1017(opencode-go,high) | 24 | 67.160 | 49.059 | 32.994 | 43.340 | 56.025 | 91.67% | 22 / 2 / 0 |
| Pi + Hy4-flash(opencode-go,high) | 12 | 82.174 | 51.747 | 31.694 | 42.128 | 55.079 | 83.33% | 10 / 2 / 0 |
| Pi + Qwen3.8-flash(opencode-go,medium) | 12 | 67.617 | 61.080 | 41.577 | 31.330 | 31.966 | 41.67% | 5 / 7 / 0 |
| Commandcode + Deepseek V4.1 Flash 1017(opencode-go,high) | 12 | 33.849 | 41.410 | 22.719 | 46.407 | 46.245 | 75.00% | 9 / 3 / 0 |
| DSH + Deepseek V4.1 Flash 1017(opencode-go,high) | 24 | 53.841 | 45.537 | 25.327 | 20.265 | 23.692 | 37.50% | 9 / 15 / 0 |

分组按 HOF、PCOF、LLCOC、HLCOC 的 IQR 内均值及全组胜率 WR 计秩。WR 权重为 2，其余四项各为 1，并列比较 LLCOC。NPC 合并两批脚本基线。人类和 NPC 的 HLCOC 记 0。 [指标说明](REPORT_METRICS.md)

### NPC

#### 总表

WR **100.00%**（20 胜 / 0 负 / 0 平）

| 指标 | 样本数（全部 / IQR） | 平均数（全部 / IQR） | 中位数（全部 / IQR） | IQR（Q1–Q3） | 极大值 | 极小值 |
| --- | --- | --- | --- | --- | --- | --- |
| HOF / 100 ↑ | 20/16 | 98.726/99.519 | 99.444/99.905 | 98.577–100.000 | 100.000 | 94.495 |
| PCOF / 100 ↑ | 20/10 | 80.675/81.018 | 81.239/81.239 | 78.555–83.212 | 88.864 | 66.281 |
| LLCOC / 100 ↑ | 20/10 | 98.292/98.843 | 98.648/98.648 | 98.022–99.732 | 99.977 | 91.156 |
| HLCOC / 100 ↑ | 20/20 | 0.000/0.000 | 0.000/0.000 | 0.000–0.000 | 0.000 | 0.000 |
| RTRA / 100 ↑ | 20/10 | 45.262/43.715 | 39.469/39.469 | 27.409–62.797 | 93.017 | 15.729 |
| 评分窗口（秒） | 20/10 | 1033.836/881.495 | 840.036/840.036 | 720.524–1089.000 | 2257.000 | 567.088 |
| 游戏时长（秒） | 19/9 | 1005.843/869.550 | 833.072/833.072 | 711.016–1074.250 | 2299.400 | 567.088 |

#### 逐局明细

| 对局 ID | 胜负 | 地图 | 对局配置 | HOF | PCOF | LLCOC | HLCOC | RTRA | 评分窗口（秒） | 游戏时长（秒） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [u8irh6ft](<output/岩浆对峙2p-20261121--23-04_npc-hardup_u8irh6ft/meta.json>) | 胜 | 岩浆对峙2p | AI Hard vs AI Hard | 99.946 | 87.233 | 99.967 | 0.000 | 34.744 | 1833.000 | — |
| [x61bwvw4](<output/10p环湖绝对平衡-20261121--23-12_npc-hardup_x61bwvw4/meta.json>) | 胜 | 10p环湖绝对平衡 | AI Hard vs AI Hard | 99.865 | 85.168 | 99.977 | 0.000 | 36.037 | 2192.000 | 2201.200 |
| [4fr0amsr](<output/2p-Odas-byTeoshebo-20261121--22-21_npc-hardup_4fr0amsr/meta.json>) | 胜 | 2p Odas byTeoshebo | AI Hard vs AI Hard | 98.866 | 88.864 | 99.949 | 0.000 | 42.201 | 2257.000 | 2299.400 |
| [usl42bd3](<output/岩浆岛(去岛)4p-20261211--19-06_npc-hardup_usl42bd3/meta.json>) | 胜 | 岩浆岛(去岛)4p | Hardup vs AI Hard | 100.000 | 81.807 | 99.922 | 0.000 | 26.616 | 833.072 | 833.072 |
| [7rqqmlrl](<output/2p-Mainkheim-byTeoshebo-20261121--23-39_npc-hardup_7rqqmlrl/meta.json>) | 胜 | 2p Mainkheim byTeoshebo | AI Hard vs AI Medium | 100.000 | 87.311 | 98.480 | 0.000 | 35.492 | 1296.000 | 1322.000 |
| [mcw37wed](<output/十字路口6p-20261211--19-06_npc-hardup_mcw37wed/meta.json>) | 胜 | 十字路口6p | Hardup vs AI Hard | 100.000 | 81.106 | 99.627 | 0.000 | 62.194 | 734.080 | 734.080 |
| [xsnvj6la](<output/岩浆对峙2p-20261211--19-06_npc-hardup_xsnvj6la/meta.json>) | 胜 | 岩浆对峙2p | Hardup vs AI Hard | 98.577 | 84.284 | 99.368 | 0.000 | 58.117 | 1064.800 | 1064.800 |
| [ve6osnyy](<output/火桥F-20261121--23-42_npc-hardup_ve6osnyy/meta.json>) | 胜 | 火桥F | AI Hard vs AI Medium | 98.759 | 82.854 | 99.355 | 0.000 | 67.345 | 776.000 | 798.000 |
| [wllaem6m](<output/火山(去岛)(8p)-20261211--19-06_npc-hardup_wllaem6m/meta.json>) | 胜 | 火山(去岛)(8p) | Hardup vs AI Hard | 99.955 | 81.372 | 98.480 | 0.000 | 15.729 | 747.648 | 747.648 |
| [h14j7jg0](<output/方岛战争-20261121--23-47_npc-hardup_h14j7jg0/meta.json>) | 胜 | 方岛战争 | AI Hard vs AI Medium | 98.879 | 79.702 | 99.922 | 0.000 | 65.264 | 1076.000 | 1083.700 |
| [mdbd4n4h](<output/2p-Odas-byTeoshebo-20261211--19-06_npc-hardup_mdbd4n4h/meta.json>) | 胜 | 2p Odas byTeoshebo | Hardup vs AI Hard | 100.000 | 80.277 | 98.074 | 0.000 | 36.738 | 991.280 | 991.280 |
| [lg5irr98](<output/火桥F-20261211--19-06_npc-hardup_lg5irr98/meta.json>) | 胜 | 火桥F | Hardup vs AI Hard | 100.000 | 80.302 | 95.986 | 0.000 | 93.017 | 567.088 | 567.088 |
| [ktesu0cg](<output/2p三岔路口-20261211--19-06_npc-hardup_ktesu0cg/meta.json>) | 胜 | 2p三岔路口 | Hardup vs AI Hard | 95.103 | 81.834 | 98.529 | 0.000 | 47.836 | 730.032 | 730.032 |
| [bchesf7y](<output/火山(去岛)(8p)-20261121--23-49_npc-hardup_bchesf7y/meta.json>) | 胜 | 火山 (8p) | AI Hard vs AI Medium | 99.559 | 81.834 | 91.156 | 0.000 | 20.663 | 1128.000 | 1223.000 |
| [aqngy773](<output/方岛战争-20261211--19-06_npc-hardup_aqngy773/meta.json>) | 胜 | 方岛战争 | Hardup vs AI Hard | 96.113 | 79.095 | 99.669 | 0.000 | 67.502 | 588.080 | 588.080 |
| [z3z0uupj](<output/10p环湖绝对平衡-20261211--19-06_npc-hardup_z3z0uupj/meta.json>) | 胜 | 10p环湖绝对平衡 | Hardup vs AI Hard | 100.000 | 74.212 | 96.452 | 0.000 | 64.606 | 638.832 | 638.832 |
| [ni6ionak](<output/Remmy-world-(2p)-By-Tstis-20261121--23-44_npc-hardup_ni6ionak/meta.json>) | 胜 | Remmy world [2p] [By Tstis] | AI Hard vs AI Medium | 99.328 | 76.420 | 96.215 | 0.000 | 27.428 | 847.000 | 912.000 |
| [krxojflz](<output/Remmy-world-(2p)-By-Tstis-20261211--19-06_npc-hardup_krxojflz/meta.json>) | 胜 | Remmy world [2p] [By Tstis] | Hardup vs AI Hard | 98.577 | 76.935 | 97.864 | 0.000 | 27.352 | 692.000 | 692.000 |
| [4u8n6kqj](<output/Whale-(2p)-By-Tstis-20261211--19-06_npc-hardup_4u8n6kqj/meta.json>) | 胜 | Whale [2p] [By Tstis] | Hardup vs AI Hard | 96.502 | 76.612 | 98.086 | 0.000 | 56.361 | 669.760 | 669.760 |
| [zozpw86f](<output/2p-Mainkheim-byTeoshebo-20261211--19-06_npc-hardup_zozpw86f/meta.json>) | 胜 | 2p Mainkheim byTeoshebo | Hardup vs AI Hard | 94.495 | 66.281 | 98.766 | 0.000 | 20.003 | 1015.040 | 1015.040 |

### 人类

#### 总表

WR **100.00%**（17 胜 / 0 负 / 0 平）

| 指标 | 样本数（全部 / IQR） | 平均数（全部 / IQR） | 中位数（全部 / IQR） | IQR（Q1–Q3） | 极大值 | 极小值 |
| --- | --- | --- | --- | --- | --- | --- |
| HOF / 100 ↑ | 17/13 | 98.130/99.697 | 100.000/100.000 | 97.101–100.000 | 100.000 | 87.519 |
| PCOF / 100 ↑ | 17/9 | 63.914/64.949 | 63.572/63.572 | 59.602–70.369 | 79.531 | 46.624 |
| LLCOC / 100 ↑ | 17/9 | 80.155/83.590 | 84.358/84.358 | 75.861–89.516 | 92.398 | 46.249 |
| HLCOC / 100 ↑ | 17/17 | 0.000/0.000 | 0.000/0.000 | 0.000–0.000 | 0.000 | 0.000 |
| RTRA / 100 ↑ | 17/13 | 82.970/90.411 | 86.307/91.471 | 72.478–100.000 | 100.000 | 48.108 |
| 评分窗口（秒） | 17/9 | 322.753/281.175 | 279.000/279.000 | 248.000–343.000 | 704.000 | 232.000 |
| 游戏时长（秒） | 17/9 | 345.744/309.155 | 299.200/299.200 | 256.100–431.500 | 719.900 | 241.400 |

#### 逐局明细

| 对局 ID | 胜负 | 地图 | 对局配置 | HOF | PCOF | LLCOC | HLCOC | RTRA | 评分窗口（秒） | 游戏时长（秒） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [8t32o8kw](<output/火山(去岛)(8p)-20261212--01-57_human_8t32o8kw/meta.json>) | 胜 | 火山(去岛)(8p) | 1 vs AI Hard | 100.000 | 74.038 | 89.516 | 0.000 | 85.452 | 243.168 | 253.984 |
| [byxiyayj](<output/火桥F-20261116--07-39_human_byxiyayj/meta.json>) | 胜 | 火桥F | 1 vs AI Hard | 100.000 | 70.369 | 89.236 | 0.000 | 100.000 | 279.000 | 305.900 |
| [ab2sdhcv](<output/Ice-Island-(2p)-20261116--08-08_human_ab2sdhcv/meta.json>) | 胜 | Ice Island (2p) | 1 vs AI Hard | 100.000 | 63.572 | 89.895 | 0.000 | 94.427 | 248.000 | 256.100 |
| [gj8ky8e7](<output/Remmy-world-(2p)-By-Tstis-20261116--07-52_human_gj8ky8e7/meta.json>) | 胜 | Remmy world [2p] [By Tstis] | 1 vs AI Hard | 92.646 | 79.531 | 90.997 | 0.000 | 87.066 | 421.000 | 434.900 |
| [stcglza6](<output/十字路口6p-20261212--01-37_human_stcglza6/meta.json>) | 胜 | 十字路口6p | 1 vs AI Hard | 100.000 | 54.911 | 92.398 | 0.000 | 72.478 | 240.064 | 251.568 |
| [2s31nymk](<output/岩浆岛(去岛)4p-20261212--01-50_human_2s31nymk/meta.json>) | 胜 | 岩浆岛(去岛)4p | 1 vs AI Hard | 100.000 | 60.000 | 89.705 | 0.000 | 100.000 | 290.576 | 303.296 |
| [n8th7b5c](<output/方岛战争-20261116--01-19_human_n8th7b5c/meta.json>) | 胜 | 方岛战争 | 1 vs AI Hard | 100.000 | 68.298 | 84.358 | 0.000 | 100.000 | 277.000 | 441.700 |
| [2taya0at](<output/2p-Odas-byTeoshebo-20261116--01-02_human_2taya0at/meta.json>) | 胜 | 2p Odas byTeoshebo | 1 vs AI Hard | 100.000 | 61.961 | 86.291 | 0.000 | 75.035 | 383.000 | 431.500 |
| [ywi2m6i5](<output/水田2P-20261116--09-58_human_ywi2m6i5/meta.json>) | 胜 | 水田2P | 1 vs AI Hard | 100.000 | 73.261 | 46.249 | 0.000 | 100.000 | 248.000 | 258.100 |
| [z24jk9k7](<output/火山(去岛)(8p)-20261116--08-02_human_z24jk9k7/meta.json>) | 胜 | 火山 (8p) | 1 vs AI Hard | 100.000 | 48.532 | 86.924 | 0.000 | 100.000 | 277.000 | 286.100 |
| [g9kqqz77](<output/Whale-(2p)-By-Tstis-20261116--09-32_human_g9kqqz77/meta.json>) | 胜 | Whale [2p] [By Tstis] | 1 vs AI Hard | 100.000 | 68.520 | 63.745 | 0.000 | 57.316 | 282.000 | 291.900 |
| [ghcrwarl](<output/2p三岔路口-20261116--09-47_human_ghcrwarl/meta.json>) | 胜 | 2p三岔路口 | 1 vs AI Hard | 98.955 | 70.845 | 65.027 | 0.000 | 86.307 | 491.000 | 500.400 |
| [6e8t0b0y](<output/水田2P-20261122--09-08_human_6e8t0b0y/meta.json>) | 胜 | 水田2P | 1 vs AI RL Hard-up | 97.101 | 69.000 | 75.861 | 0.000 | 66.369 | 704.000 | 719.900 |
| [vkjc0ovz](<output/10p环湖绝对平衡-20261116--10-03_human_vkjc0ovz/meta.json>) | 胜 | 10p环湖绝对平衡 | 1 vs AI Hard | 100.000 | 59.602 | 72.310 | 0.000 | 63.360 | 242.000 | 251.400 |
| [0i2ubv5m](<output/2p-Mainkheim-byTeoshebo-20261116--07-46_human_0i2ubv5m/meta.json>) | 胜 | 2p Mainkheim byTeoshebo | 1 vs AI Hard | 94.951 | 63.217 | 79.694 | 0.000 | 48.108 | 286.000 | 299.200 |
| [yp9ux2ts](<output/岩浆对峙2p-20261116--09-40_human_yp9ux2ts/meta.json>) | 胜 | 岩浆对峙2p | 1 vs AI Hard | 97.039 | 54.251 | 83.210 | 0.000 | 91.471 | 343.000 | 350.300 |
| [2i3jdze8](<output/Lake-(2p)-20261116--08-14_human_2i3jdze8/meta.json>) | 胜 | Lake (2p) | 1 vs AI Hard | 87.519 | 46.624 | 77.220 | 0.000 | 83.101 | 232.000 | 241.400 |

### Pi + Deepseek V4.1 Flash 1017(opencode-go,high)

#### 总表

WR **100.00%**（12 胜 / 0 负 / 0 平）

| 指标 | 样本数（全部 / IQR） | 平均数（全部 / IQR） | 中位数（全部 / IQR） | IQR（Q1–Q3） | 极大值 | 极小值 |
| --- | --- | --- | --- | --- | --- | --- |
| HOF / 100 ↑ | 12/6 | 66.534/66.469 | 66.338/66.338 | 57.125–75.701 | 85.251 | 48.195 |
| PCOF / 100 ↑ | 12/6 | 49.370/49.135 | 49.024/49.024 | 42.683–56.279 | 61.620 | 34.205 |
| LLCOC / 100 ↑ | 12/6 | 40.350/39.895 | 36.742/36.742 | 31.020–55.173 | 65.306 | 13.137 |
| HLCOC / 100 ↑ | 12/6 | 44.245/44.530 | 45.030/45.030 | 41.110–47.710 | 53.360 | 29.020 |
| RTRA / 100 ↑ | 12/6 | 55.304/55.857 | 56.638/56.638 | 42.431–68.920 | 88.261 | 18.687 |
| 评分窗口（秒） | 12/6 | 568.873/559.483 | 549.512/549.512 | 515.444–618.284 | 749.072 | 423.328 |
| 游戏时长（秒） | 12/6 | 585.577/577.461 | 570.872/570.872 | 531.468–638.612 | 761.248 | 437.568 |

#### 逐局明细

| 对局 ID | 胜负 | 地图 | 对局配置 | HOF | PCOF | LLCOC | HLCOC | RTRA | 评分窗口（秒） | 游戏时长（秒） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [fulqbui1](<output/火桥F-20261211--09-43_deepseek-v4.1-flash_pi_fulqbui1/meta.json>) | 胜 | 火桥F | 1 vs AI Medium | 81.816 | 58.708 | 60.863 | 45.040 | 59.006 | 488.480 | 502.272 |
| [r439pp6s](<output/10p环湖绝对平衡-20261211--10-05_deepseek-v4.1-flash_pi_r439pp6s/meta.json>) | 胜 | 10p环湖绝对平衡 | 1 vs AI Medium | 85.251 | 42.755 | 65.306 | 47.100 | 88.261 | 423.328 | 437.568 |
| [c7mm0prt](<output/2p-Odas-byTeoshebo-20261211--09-43_deepseek-v4.1-flash_pi_c7mm0prt/meta.json>) | 胜 | 2p Odas byTeoshebo | 1 vs AI Medium | 73.872 | 61.620 | 63.795 | 43.340 | 54.509 | 660.512 | 674.336 |
| [hlhcfrtc](<output/Remmy-world-(2p)-By-Tstis-20261211--10-04_deepseek-v4.1-flash_pi_hlhcfrtc/meta.json>) | 胜 | Remmy world [2p] [By Tstis] | 1 vs AI Medium | 81.187 | 55.469 | 35.612 | 52.960 | 58.766 | 536.256 | 550.864 |
| [ondqncpt](<output/2p三岔路口-20261211--09-42_deepseek-v4.1-flash_pi_ondqncpt/meta.json>) | 胜 | 2p三岔路口 | 1 vs AI Medium | 69.139 | 54.723 | 35.092 | 49.540 | 79.806 | 604.208 | 626.704 |
| [tzg9hw6s](<output/方岛战争-20261211--09-42_deepseek-v4.1-flash_pi_tzg9hw6s/meta.json>) | 胜 | 方岛战争 | 1 vs AI Medium | 66.547 | 58.793 | 43.275 | 38.520 | 51.761 | 475.776 | 486.576 |
| [qvk1fa00](<output/岩浆对峙2p-20261211--10-04_deepseek-v4.1-flash_pi_qvk1fa00/meta.json>) | 胜 | 岩浆对峙2p | 1 vs AI Medium | 53.161 | 41.836 | 37.873 | 53.360 | 68.563 | 597.408 | 604.256 |
| [fvmafdne](<output/Whale-(2p)-By-Tstis-20261211--09-42_deepseek-v4.1-flash_pi_fvmafdne/meta.json>) | 胜 | Whale [2p] [By Tstis] | 1 vs AI Medium | 49.979 | 43.325 | 53.276 | 40.360 | 69.992 | 562.768 | 581.008 |
| [2xt1strr](<output/2p-Mainkheim-byTeoshebo-20261211--09-43_deepseek-v4.1-flash_pi_2xt1strr/meta.json>) | 胜 | 2p Mainkheim byTeoshebo | 1 vs AI Medium | 58.446 | 55.212 | 13.137 | 45.020 | 18.687 | 749.072 | 761.248 |
| [g0fd8txe](<output/岩浆岛(去岛)4p-20261211--10-05_deepseek-v4.1-flash_pi_g0fd8txe/meta.json>) | 胜 | 岩浆岛(去岛)4p | 1 vs AI Medium | 64.681 | 43.325 | 34.245 | 41.360 | 42.535 | 524.432 | 541.200 |
| [0mio7dd9](<output/十字路口6p-20261211--10-04_deepseek-v4.1-flash_pi_0mio7dd9/meta.json>) | 胜 | 十字路口6p | 1 vs AI Medium | 66.128 | 42.467 | 21.346 | 29.020 | 42.118 | 672.416 | 700.160 |
| [lgrfhvic](<output/火山(去岛)(8p)-20261211--10-05_deepseek-v4.1-flash_pi_lgrfhvic/meta.json>) | 胜 | 火山(去岛)(8p) | 1 vs AI Medium | 48.195 | 34.205 | 20.384 | 45.320 | 29.645 | 531.824 | 560.736 |

### DSH Headless + Deepseek V4.1 Flash 1017(opencode-go,high)

#### 总表

WR **91.67%**（11 胜 / 1 负 / 0 平）

| 指标 | 样本数（全部 / IQR） | 平均数（全部 / IQR） | 中位数（全部 / IQR） | IQR（Q1–Q3） | 极大值 | 极小值 |
| --- | --- | --- | --- | --- | --- | --- |
| HOF / 100 ↑ | 12/6 | 74.816/75.562 | 75.347/75.347 | 67.837–85.712 | 94.362 | 49.967 |
| PCOF / 100 ↑ | 12/6 | 58.326/56.355 | 56.259/56.259 | 49.003–65.238 | 89.656 | 34.839 |
| LLCOC / 100 ↑ | 12/6 | 39.227/40.382 | 39.094/39.094 | 29.426–51.306 | 82.452 | 0.000 |
| HLCOC / 100 ↑ | 12/6 | 44.275/41.767 | 41.630/41.630 | 38.905–47.605 | 59.900 | 31.280 |
| RTRA / 100 ↑ | 12/6 | 53.547/52.011 | 58.636/58.636 | 26.990–72.922 | 88.680 | 21.979 |
| 评分窗口（秒） | 12/6 | 760.701/682.619 | 505.064/505.064 | 433.032–1122.928 | 1369.536 | 376.896 |
| 游戏时长（秒） | 12/6 | 776.089/696.600 | 518.280/518.280 | 445.896–1139.644 | 1399.136 | 388.240 |

#### 逐局明细

| 对局 ID | 胜负 | 地图 | 对局配置 | HOF | PCOF | LLCOC | HLCOC | RTRA | 评分窗口（秒） | 游戏时长（秒） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [n07w3tr1](<output/Whale-(2p)-By-Tstis-20261212--00-53_deepseek-v4.1-flash_dsh-headless_n07w3tr1/meta.json>) | 胜 | Whale [2p] [By Tstis] | 1 vs AI Medium | 77.442 | 59.404 | 49.808 | 59.700 | 58.365 | 416.208 | 428.640 |
| [138p711h](<output/2p三岔路口-20261212--00-53_deepseek-v4.1-flash_dsh-headless_138p711h/meta.json>) | 胜 | 2p三岔路口 | 1 vs AI Medium | 91.770 | 74.038 | 34.628 | 44.540 | 87.460 | 1075.328 | 1089.248 |
| [hwob0znr](<output/十字路口6p-20261212--01-46_deepseek-v4.1-flash_dsh-headless_hwob0znr/meta.json>) | 胜 | 十字路口6p | 1 vs AI Medium | 74.078 | 48.629 | 60.214 | 59.900 | 58.907 | 376.896 | 388.240 |
| [vy7vc3fj](<output/2p-Odas-byTeoshebo-20261212--00-53_deepseek-v4.1-flash_dsh-headless_vy7vc3fj/meta.json>) | 胜 | 2p Odas byTeoshebo | 1 vs AI Medium | 76.616 | 66.549 | 46.706 | 41.680 | 21.979 | 1264.896 | 1288.848 |
| [4qxqy6r1](<output/方岛战争-20261212--01-16_deepseek-v4.1-flash_dsh-headless_4qxqy6r1/meta.json>) | 胜 | 方岛战争 | 1 vs AI Medium | 93.899 | 55.156 | 39.924 | 43.120 | 36.108 | 438.640 | 451.648 |
| [fsc2zl3y](<output/火桥F-20261212--00-54_deepseek-v4.1-flash_dsh-headless_fsc2zl3y/meta.json>) | 胜 | 火桥F | 1 vs AI Medium | 83.693 | 57.362 | 32.961 | 56.800 | 68.458 | 406.016 | 411.552 |
| [xj9jd4mj](<output/岩浆对峙2p-20261212--01-46_deepseek-v4.1-flash_dsh-headless_xj9jd4mj/meta.json>) | 负 | 岩浆对峙2p | 1 vs AI Medium | 94.362 | 89.656 | 82.452 | 31.280 | 22.766 | 1199.152 | 1217.056 |
| [ddfh4lob](<output/火山(去岛)(8p)-20261212--01-46_deepseek-v4.1-flash_dsh-headless_ddfh4lob/meta.json>) | 胜 | 火山(去岛)(8p) | 1 vs AI Medium | 69.091 | 52.282 | 55.798 | 39.620 | 86.314 | 475.792 | 489.248 |
| [tnzgm3xb](<output/2p-Mainkheim-byTeoshebo-20261212--00-53_deepseek-v4.1-flash_dsh-headless_tnzgm3xb/meta.json>) | 胜 | 2p Mainkheim byTeoshebo | 1 vs AI Medium | 72.452 | 64.801 | 0.000 | 36.260 | 28.223 | 1369.536 | 1399.136 |
| [oz8ourhg](<output/岩浆岛(去岛)4p-20261212--01-46_deepseek-v4.1-flash_dsh-headless_oz8ourhg/meta.json>) | 胜 | 岩浆岛(去岛)4p | 1 vs AI Medium | 50.347 | 48.067 | 38.264 | 41.580 | 62.007 | 1097.520 | 1113.840 |
| [alvji4g1](<output/10p环湖绝对平衡-20261212--01-46_deepseek-v4.1-flash_dsh-headless_alvji4g1/meta.json>) | 胜 | 10p环湖绝对平衡 | 1 vs AI Medium | 64.076 | 49.128 | 18.821 | 36.760 | 88.680 | 474.096 | 488.304 |
| [7tbvoqfb](<output/Remmy-world-(2p)-By-Tstis-20261212--01-46_deepseek-v4.1-flash_dsh-headless_7tbvoqfb/meta.json>) | 胜 | Remmy world [2p] [By Tstis] | 1 vs AI Medium | 49.967 | 34.839 | 11.154 | 40.060 | 23.291 | 534.336 | 547.312 |

### Opencodev2 + Deepseek V4.1 Flash 1017(opencode-go,high)

#### 总表

WR **91.67%**（22 胜 / 2 负 / 0 平）

| 指标 | 样本数（全部 / IQR） | 平均数（全部 / IQR） | 中位数（全部 / IQR） | IQR（Q1–Q3） | 极大值 | 极小值 |
| --- | --- | --- | --- | --- | --- | --- |
| HOF / 100 ↑ | 24/12 | 64.680/67.160 | 66.227/66.227 | 54.984–81.038 | 95.606 | 21.933 |
| PCOF / 100 ↑ | 24/12 | 50.526/49.059 | 48.058/48.058 | 44.407–57.994 | 73.542 | 33.487 |
| LLCOC / 100 ↑ | 24/12 | 35.109/32.994 | 31.445/31.445 | 24.775–43.323 | 75.012 | 12.995 |
| HLCOC / 100 ↑ | 24/12 | 43.501/43.340 | 43.260/43.260 | 38.895–48.770 | 55.340 | 28.040 |
| RTRA / 100 ↑ | 24/12 | 56.287/56.025 | 55.889/55.889 | 31.188–78.692 | 100.000 | 14.542 |
| 评分窗口（秒） | 24/12 | 763.007/682.272 | 629.040/629.040 | 568.368–900.860 | 1462.592 | 426.736 |
| 游戏时长（秒） | 24/12 | 775.963/695.435 | 642.264/642.264 | 584.756–911.084 | 1478.064 | 438.320 |

#### 逐局明细

| 对局 ID | 胜负 | 地图 | 对局配置 | HOF | PCOF | LLCOC | HLCOC | RTRA | 评分窗口（秒） | 游戏时长（秒） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [pu7vn05c](<output/方岛战争-20261211--10-43_deepseek-v4.1-flash_opencodev2_pu7vn05c/meta.json>) | 胜 | 方岛战争 | 1 vs AI Medium | 95.606 | 72.926 | 75.012 | 50.760 | 43.289 | 691.024 | 704.544 |
| [ue1bj1s6](<output/2p三岔路口-20261211--10-43_deepseek-v4.1-flash_opencodev2_ue1bj1s6/meta.json>) | 胜 | 2p三岔路口 | 1 vs AI Medium | 86.035 | 73.542 | 64.138 | 51.200 | 73.365 | 609.360 | 619.824 |
| [o4msf04z](<output/2p-Mainkheim-byTeoshebo-20261211--10-44_deepseek-v4.1-flash_opencodev2_o4msf04z/meta.json>) | 胜 | 2p Mainkheim byTeoshebo | 1 vs AI Medium | 83.205 | 55.178 | 46.883 | 51.720 | 46.744 | 887.920 | 898.880 |
| [ldzwgkhg](<output/十字路口6p-20261212--00-50_deepseek-v4.1-flash_opencodev2_ldzwgkhg/meta.json>) | 胜 | 十字路口6p | 1 vs AI Medium | 58.140 | 59.478 | 48.671 | 55.340 | 70.663 | 939.680 | 947.696 |
| [oe0b8tha](<output/火桥F-20261211--10-44_deepseek-v4.1-flash_opencodev2_oe0b8tha/meta.json>) | 胜 | 火桥F | 1 vs AI Medium | 76.056 | 60.834 | 47.522 | 46.320 | 77.919 | 837.024 | 845.088 |
| [iiay19oy](<output/火山(去岛)(8p)-20261211--11-46_deepseek-v4.1-flash_opencodev2_iiay19oy/meta.json>) | 胜 | 火山(去岛)(8p) | 1 vs AI Medium | 87.604 | 50.482 | 33.365 | 48.320 | 100.000 | 519.648 | 529.712 |
| [3vxizeri](<output/Remmy-world-(2p)-By-Tstis-20261211--11-45_deepseek-v4.1-flash_opencodev2_3vxizeri/meta.json>) | 胜 | Remmy world [2p] [By Tstis] | 1 vs AI Medium | 66.411 | 44.484 | 42.136 | 54.640 | 65.035 | 560.016 | 572.816 |
| [g1gjoaed](<output/2p-Odas-byTeoshebo-20261211--10-44_deepseek-v4.1-flash_opencodev2_g1gjoaed/meta.json>) | 胜 | 2p Odas byTeoshebo | 1 vs AI Medium | 82.770 | 46.812 | 41.909 | 43.240 | 39.827 | 622.784 | 632.656 |
| [ef1smqvs](<output/岩浆对峙2p-20261211--11-45_deepseek-v4.1-flash_opencodev2_ef1smqvs/meta.json>) | 胜 | 岩浆对峙2p | 1 vs AI Medium | 66.042 | 54.076 | 40.883 | 44.060 | 31.279 | 635.296 | 644.976 |
| [9kyemxcb](<output/2p-Mainkheim-byTeoshebo-20261211--23-13_deepseek-v4.1-flash_opencodev2_9kyemxcb/meta.json>) | 胜 | 2p Mainkheim byTeoshebo | 1 vs AI Medium | 72.913 | 61.257 | 20.132 | 43.280 | 23.793 | 1305.024 | 1317.024 |
| [56ttwq0u](<output/岩浆岛(去岛)4p-20261212--00-51_deepseek-v4.1-flash_opencodev2_56ttwq0u/meta.json>) | 胜 | 岩浆岛(去岛)4p | 1 vs AI Medium | 82.262 | 43.600 | 27.117 | 42.080 | 87.511 | 561.312 | 572.480 |
| [9ax0d76o](<output/Whale-(2p)-By-Tstis-20261211--23-13_deepseek-v4.1-flash_opencodev2_9ax0d76o/meta.json>) | 胜 | Whale [2p] [By Tstis] | 1 vs AI Medium | 53.996 | 44.367 | 37.836 | 44.160 | 85.540 | 446.288 | 460.112 |
| [x3sbejo2](<output/Whale-(2p)-By-Tstis-20261211--10-43_deepseek-v4.1-flash_opencodev2_x3sbejo2/meta.json>) | 胜 | Whale [2p] [By Tstis] | 1 vs AI Medium | 75.900 | 50.746 | 26.532 | 38.140 | 30.914 | 426.736 | 438.320 |
| [agfn65x0](<output/岩浆岛(去岛)4p-20261211--11-46_deepseek-v4.1-flash_opencodev2_agfn65x0/meta.json>) | 胜 | 岩浆岛(去岛)4p | 1 vs AI Medium | 80.630 | 49.305 | 23.748 | 36.680 | 14.542 | 1438.528 | 1447.360 |
| [rvf3bx1y](<output/Remmy-world-(2p)-By-Tstis-20261211--23-51_deepseek-v4.1-flash_opencodev2_rvf3bx1y/meta.json>) | 胜 | Remmy world [2p] [By Tstis] | 1 vs AI Medium | 55.792 | 44.421 | 36.475 | 41.160 | 39.168 | 617.264 | 639.552 |
| [g5gg1d8u](<output/10p环湖绝对平衡-20261211--23-51_deepseek-v4.1-flash_opencodev2_g5gg1d8u/meta.json>) | 负 | 10p环湖绝对平衡 | 1 vs AI Medium | 77.405 | 57.976 | 29.524 | 43.840 | 27.530 | 1462.592 | 1478.064 |
| [0730gbmj](<output/2p三岔路口-20261211--23-13_deepseek-v4.1-flash_opencodev2_0730gbmj/meta.json>) | 胜 | 2p三岔路口 | 1 vs AI Medium | 55.313 | 44.828 | 28.443 | 38.820 | 80.764 | 578.208 | 593.120 |
| [fpn4qovf](<output/方岛战争-20261211--23-13_deepseek-v4.1-flash_opencodev2_fpn4qovf/meta.json>) | 胜 | 方岛战争 | 1 vs AI Medium | 46.330 | 44.818 | 25.117 | 43.240 | 33.222 | 492.896 | 508.832 |
| [qpm4z8a5](<output/火桥F-20261211--23-14_deepseek-v4.1-flash_opencodev2_qpm4z8a5/meta.json>) | 胜 | 火桥F | 1 vs AI Medium | 26.696 | 40.000 | 52.179 | 34.080 | 78.099 | 604.512 | 613.520 |
| [gbfr0zzk](<output/岩浆对峙2p-20261211--23-50_deepseek-v4.1-flash_opencodev2_gbfr0zzk/meta.json>) | 胜 | 岩浆对峙2p | 1 vs AI Medium | 44.570 | 45.576 | 26.595 | 34.400 | 100.000 | 570.720 | 588.736 |
| [02znqxo8](<output/十字路口6p-20261211--11-46_deepseek-v4.1-flash_opencodev2_02znqxo8/meta.json>) | 胜 | 十字路口6p | 1 vs AI Medium | 35.381 | 33.487 | 19.830 | 50.120 | 73.688 | 705.600 | 726.752 |
| [rl1ev1lc](<output/10p环湖绝对平衡-20261211--11-46_deepseek-v4.1-flash_opencodev2_rl1ev1lc/meta.json>) | 胜 | 10p环湖绝对平衡 | 1 vs AI Medium | 61.639 | 40.763 | 16.631 | 41.460 | 27.723 | 827.552 | 837.568 |
| [y5apum0z](<output/2p-Odas-byTeoshebo-20261211--23-13_deepseek-v4.1-flash_opencodev2_y5apum0z/meta.json>) | 胜 | 2p Odas byTeoshebo | 1 vs AI Medium | 21.933 | 35.611 | 12.995 | 38.920 | 80.469 | 966.384 | 988.464 |
| [537mxu1o](<output/火山(去岛)(8p)-20261211--23-51_deepseek-v4.1-flash_opencodev2_537mxu1o/meta.json>) | 负 | 火山(去岛)(8p) | 1 vs AI Medium | 59.685 | 58.048 | 18.943 | 28.040 | 19.799 | 1005.792 | 1017.008 |

### Pi + Hy4-flash(opencode-go,high)

#### 总表

WR **83.33%**（10 胜 / 2 负 / 0 平）

| 指标 | 样本数（全部 / IQR） | 平均数（全部 / IQR） | 中位数（全部 / IQR） | IQR（Q1–Q3） | 极大值 | 极小值 |
| --- | --- | --- | --- | --- | --- | --- |
| HOF / 100 ↑ | 12/6 | 82.238/82.174 | 81.537/81.537 | 76.421–89.544 | 94.367 | 68.538 |
| PCOF / 100 ↑ | 12/6 | 53.002/51.747 | 54.152/54.152 | 41.453–58.460 | 76.484 | 34.000 |
| LLCOC / 100 ↑ | 12/6 | 31.045/31.694 | 31.230/31.230 | 19.780–42.868 | 58.342 | 5.890 |
| HLCOC / 100 ↑ | 11/5 | 41.404/42.128 | 42.380/42.380 | 36.820–45.830 | 52.220 | 30.440 |
| RTRA / 100 ↑ | 12/6 | 57.337/55.079 | 55.852/55.852 | 39.949–72.264 | 93.017 | 27.803 |
| 评分窗口（秒） | 12/6 | 574.525/504.517 | 465.232/465.232 | 418.540–766.964 | 957.760 | 285.376 |
| 游戏时长（秒） | 12/6 | 591.045/521.325 | 477.568/477.568 | 433.316–787.084 | 968.096 | 301.312 |

#### 逐局明细

| 对局 ID | 胜负 | 地图 | 对局配置 | HOF | PCOF | LLCOC | HLCOC | RTRA | 评分窗口（秒） | 游戏时长（秒） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [clcsbwoq](<output/岩浆对峙2p-20261215--10-10_hy4-flash_pi_clcsbwoq/meta.json>) | 胜 | 岩浆对峙2p | 1 vs AI Medium | 93.771 | 75.060 | 58.342 | 40.700 | 41.551 | 454.848 | 465.440 |
| [v2a9o5az](<output/2p三岔路口-20261215--10-08_hy4-flash_pi_v2a9o5az/meta.json>) | 胜 | 2p三岔路口 | 1 vs AI Medium | 94.367 | 76.484 | 42.843 | 40.240 | 70.995 | 736.240 | 753.920 |
| [y68hkc71](<output/Remmy-world-(2p)-By-Tstis-20261215--10-11_hy4-flash_pi_y68hkc71/meta.json>) | 胜 | Remmy world [2p] [By Tstis] | 1 vs AI Medium | 92.659 | 57.644 | 29.971 | 49.820 | 76.070 | 421.072 | 434.576 |
| [3xt2ozz7](<output/火桥F-20261215--10-08_hy4-flash_pi_3xt2ozz7/meta.json>) | 胜 | 火桥F | 1 vs AI Medium | 84.562 | 60.910 | 42.944 | 42.380 | 65.644 | 418.240 | 429.536 |
| [t08a7pgy](<output/Whale-(2p)-By-Tstis-20261215--09-49_hy4-flash_pi_t08a7pgy/meta.json>) | 胜 | Whale [2p] [By Tstis] | 1 vs AI Medium | 78.512 | 42.043 | 34.487 | 46.860 | 53.852 | 520.688 | 537.488 |
| [2al0q0c5](<output/岩浆岛(去岛)4p-20261214--16-42_hy4-flash_pi_2al0q0c5/meta.json>) | 胜 | 岩浆岛(去岛)4p | 1 vs AI Medium | 88.506 | 55.875 | 32.488 | 33.400 | 40.576 | 475.616 | 489.696 |
| [ygkdja6f](<output/方岛战争-20261215--09-49_hy4-flash_pi_ygkdja6f/meta.json>) | 胜 | 方岛战争 | 1 vs AI Medium | 77.533 | 34.000 | 21.154 | 52.220 | 93.017 | 411.568 | 425.360 |
| [z3i7nv8f](<output/火山(去岛)(8p)-20261215--10-11_hy4-flash_pi_z3i7nv8f/meta.json>) | 胜 | 火山(去岛)(8p) | 1 vs AI Medium | 86.256 | 39.684 | 29.219 | 30.440 | 33.594 | 418.640 | 446.832 |
| [y1a11mvl](<output/十字路口6p-20261215--10-11_hy4-flash_pi_y1a11mvl/meta.json>) | 胜 | 十字路口6p | 1 vs AI Medium | 71.395 | 39.403 | 51.515 | — | 89.020 | 285.376 | 301.312 |
| [jw5pwwit](<output/2p-Odas-byTeoshebo-20261215--10-08_hy4-flash_pi_jw5pwwit/meta.json>) | 胜 | 2p Odas byTeoshebo | 1 vs AI Medium | 73.086 | 52.429 | 8.029 | 32.060 | 57.853 | 859.136 | 886.576 |
| [k9qpv8z5](<output/10p环湖绝对平衡-20261215--10-11_hy4-flash_pi_k9qpv8z5/meta.json>) | 负 | 10p环湖绝对平衡 | 1 vs AI Medium | 77.675 | 56.733 | 5.890 | 42.520 | 38.068 | 957.760 | 968.096 |
| [ahdovevg](<output/2p-Mainkheim-byTeoshebo-20261215--09-49_hy4-flash_pi_ahdovevg/meta.json>) | 负 | 2p Mainkheim byTeoshebo | 1 vs AI Medium | 68.538 | 45.760 | 15.660 | 44.800 | 27.803 | 935.120 | 953.712 |

十字路口6p的评分窗口不足 300 秒，HLCOC 按现行规则留空。

#### Pi 会话用量与时延

| 指标 | 12 局统计 |
| --- | --- |
| Input Tokens (Avg.) | 8,452,834.17 |
| Output Tokens (Avg.) | 33,684.08 |
| Output Reasoning Tokens (Avg.) | 22,694.92 |
| Cache Hit Rate | 97.25% |
| Peak Context (Max.) | 212,239 tokens |
| LLM Calls (Avg.) | 104.33 |
| Tool Calls (Avg.) | 103.92 |
| Execution Time (Avg.) | 710.64 s |
| Inference Latency (Avg.) | 6.049 s |

Input 包含缓存读写，缓存命中率按全部输入 token 加权。Peak Context 取单次请求的最大输入加输出。Output 包含推理 token。Tool Calls 按 Pi 记录的外层工具调用计数。Execution Time 从评测提示发出算到最终回复写入。Inference Latency 按模型调用的完整响应耗时计算，含一条用量为零的失败请求。

### Pi + Qwen3.8-flash(opencode-go,medium)

#### 总表

WR **41.67%**（5 胜 / 7 负 / 0 平）

| 指标 | 样本数（全部 / IQR） | 平均数（全部 / IQR） | 中位数（全部 / IQR） | IQR（Q1–Q3） | 极大值 | 极小值 |
| --- | --- | --- | --- | --- | --- | --- |
| HOF / 100 ↑ | 12/6 | 64.524/67.617 | 75.445/75.445 | 37.728–83.476 | 95.742 | 30.316 |
| PCOF / 100 ↑ | 12/6 | 63.137/61.080 | 61.974/61.974 | 42.437–81.291 | 95.000 | 40.200 |
| LLCOC / 100 ↑ | 12/6 | 40.289/41.577 | 40.058/40.058 | 32.097–53.116 | 67.093 | 8.871 |
| HLCOC / 100 ↑ | 12/6 | 31.200/31.330 | 31.330/31.330 | 25.435–37.215 | 49.440 | 17.200 |
| RTRA / 100 ↑ | 12/6 | 37.798/31.966 | 33.570/33.570 | 20.974–48.608 | 76.221 | 17.583 |
| 评分窗口（秒） | 12/6 | 987.893/959.909 | 949.840/949.840 | 732.080–1161.372 | 1578.352 | 555.440 |
| 游戏时长（秒） | 12/6 | 1015.103/981.357 | 967.008/967.008 | 761.304–1194.572 | 1616.208 | 573.632 |

#### 逐局明细

| 对局 ID | 胜负 | 地图 | 对局配置 | HOF | PCOF | LLCOC | HLCOC | RTRA | 评分窗口（秒） | 游戏时长（秒） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [vbfa1lr3](<output/2p三岔路口-20261215--19-30_qwen3.8-flash_pi_vbfa1lr3/meta.json>) | 胜 | 2p三岔路口 | 1 vs AI Medium | 82.964 | 79.851 | 67.093 | 31.040 | 32.927 | 1494.928 | 1534.384 |
| [no8wg60z](<output/Remmy-world-[2p]-[By-Tstis]-20261215--19-53_qwen3.8-flash_pi_no8wg60z/meta.json>) | 负 | Remmy world [2p] [By Tstis] | 1v1 AI Medium | 93.543 | 95.000 | 53.537 | 37.740 | 23.913 | 1578.352 | 1616.208 |
| [volqhg15](<output/十字路口6p-20261215--19-53_qwen3.8-flash_pi_volqhg15/meta.json>) | 负 | 十字路口6p | 1 vs AI Medium | 95.742 | 85.613 | 65.884 | 31.620 | 43.608 | 907.648 | 925.584 |
| [vj8vek7q](<output/Whale-[2p]-[By-Tstis]-20261215--20-30_qwen3.8-flash_pi_vj8vek7q/meta.json>) | 胜 | Whale [2p] [By Tstis] | 1v1 AI Medium | 39.298 | 42.580 | 36.671 | 49.440 | 63.684 | 555.440 | 573.632 |
| [5wt7hnsc](<output/2p-Odas-byTeoshebo-20261215--19-30_qwen3.8-flash_pi_5wt7hnsc/meta.json>) | 胜 | 2p Odas byTeoshebo | 1 vs AI Medium | 48.980 | 54.262 | 33.911 | 38.100 | 34.213 | 848.512 | 863.712 |
| [933wpcho](<output/岩浆对峙2p-20261215--19-37_qwen3.8-flash_pi_933wpcho/meta.json>) | 负 | 岩浆对峙2p | 1 vs AI Medium | 83.270 | 87.958 | 52.976 | 35.660 | 20.247 | 1118.656 | 1143.472 |
| [br0mzcsu](<output/10p环湖绝对平衡-20261215--19-53_qwen3.8-flash_pi_br0mzcsu/meta.json>) | 负 | 10p环湖绝对平衡 | 1 vs AI Medium | 84.095 | 65.839 | 43.445 | 37.040 | 20.439 | 1131.056 | 1155.680 |
| [fwb828ma](<output/火桥F-20261215--19-30_qwen3.8-flash_pi_fwb828ma/meta.json>) | 负 | 火桥F | 1 vs AI Medium | 67.926 | 62.224 | 49.334 | 17.200 | 21.153 | 761.552 | 791.264 |
| [ktd6sc8s](<output/方岛战争-20261215--19-20_qwen3.8-flash_pi_ktd6sc8s/meta.json>) | 胜 | 方岛战争 | 1 vs AI Medium | 30.316 | 42.009 | 33.125 | 20.860 | 63.607 | 570.560 | 586.192 |
| [oo268fbi](<output/火山(去岛)(8p)-20261215--19-59_qwen3.8-flash_pi_oo268fbi/meta.json>) | 负 | 火山(去岛)(8p) | 1 vs AI Medium | 83.267 | 61.725 | 9.610 | 26.400 | 35.980 | 1252.320 | 1311.248 |
| [xcejk7ko](<output/岩浆岛(去岛)4p-20261215--20-00_qwen3.8-flash_pi_xcejk7ko/meta.json>) | 胜 | 岩浆岛(去岛)4p | 1 vs AI Medium | 31.865 | 40.200 | 8.871 | 23.080 | 76.221 | 992.032 | 1008.432 |
| [k3kdenvy](<output/2p-Mainkheim-byTeoshebo-20261215--19-30_qwen3.8-flash_pi_k3kdenvy/meta.json>) | 负 | 2p Mainkheim byTeoshebo | 1 vs AI Medium | 33.019 | 40.385 | 29.013 | 26.220 | 17.583 | 643.664 | 671.424 |

### Commandcode + Deepseek V4.1 Flash 1017(opencode-go,high)

#### 总表

WR **75.00%**（9 胜 / 3 负 / 0 平）

| 指标 | 样本数（全部 / IQR） | 平均数（全部 / IQR） | 中位数（全部 / IQR） | IQR（Q1–Q3） | 极大值 | 极小值 |
| --- | --- | --- | --- | --- | --- | --- |
| HOF / 100 ↑ | 12/6 | 34.239/33.849 | 34.433/34.433 | 26.404–41.979 | 48.561 | 17.803 |
| PCOF / 100 ↑ | 12/6 | 41.004/41.410 | 41.678/41.678 | 37.492–43.753 | 50.776 | 32.524 |
| LLCOC / 100 ↑ | 12/6 | 23.129/22.719 | 21.261/21.261 | 17.687–30.518 | 39.760 | 0.000 |
| HLCOC / 100 ↑ | 12/6 | 46.160/46.407 | 46.310/46.310 | 43.255–50.040 | 54.820 | 35.420 |
| RTRA / 100 ↑ | 12/6 | 48.760/46.245 | 43.212/43.212 | 29.555–70.978 | 100.000 | 7.345 |
| 评分窗口（秒） | 12/6 | 852.344/782.395 | 693.784/693.784 | 556.868–1148.164 | 1587.568 | 475.328 |
| 游戏时长（秒） | 12/6 | 864.055/793.928 | 704.800/704.800 | 570.832–1161.928 | 1599.504 | 487.488 |

#### 逐局明细

| 对局 ID | 胜负 | 地图 | 对局配置 | HOF | PCOF | LLCOC | HLCOC | RTRA | 评分窗口（秒） | 游戏时长（秒） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [8b88mwex](<output/2p三岔路口-20261211--16-44_deepseek-v4.1-flash_commandcode_8b88mwex/meta.json>) | 胜 | 2p三岔路口 | 1 vs AI Medium | 48.561 | 43.742 | 36.472 | 54.340 | 54.827 | 691.312 | 702.416 |
| [sf9rwhlk](<output/岩浆岛(去岛)4p-20261211--17-23_deepseek-v4.1-flash_commandcode_sf9rwhlk/meta.json>) | 胜 | 岩浆岛(去岛)4p | 1 vs AI Medium | 17.803 | 50.776 | 32.539 | 48.660 | 51.160 | 1124.256 | 1138.768 |
| [4nkhebb5](<output/Remmy-world-(2p)-By-Tstis-20261211--17-23_deepseek-v4.1-flash_commandcode_4nkhebb5/meta.json>) | 胜 | Remmy world [2p] [By Tstis] | 1 vs AI Medium | 28.027 | 40.225 | 39.760 | 40.900 | 32.580 | 565.360 | 580.128 |
| [vrlzsicr](<output/火山(去岛)(8p)-20261211--17-23_deepseek-v4.1-flash_commandcode_vrlzsicr/meta.json>) | 胜 | 火山(去岛)(8p) | 1 vs AI Medium | 27.078 | 41.708 | 29.845 | 44.040 | 35.263 | 696.256 | 707.184 |
| [vfc1zq7c](<output/Whale-(2p)-By-Tstis-20261211--16-44_deepseek-v4.1-flash_commandcode_vfc1zq7c/meta.json>) | 胜 | Whale [2p] [By Tstis] | 1 vs AI Medium | 48.153 | 35.077 | 18.940 | 46.240 | 100.000 | 475.328 | 487.488 |
| [mroagf7n](<output/10p环湖绝对平衡-20261211--17-23_deepseek-v4.1-flash_commandcode_mroagf7n/meta.json>) | 胜 | 10p环湖绝对平衡 | 1 vs AI Medium | 23.013 | 36.353 | 27.210 | 54.180 | 68.661 | 662.592 | 672.560 |
| [fx2dycgt](<output/2p-Odas-byTeoshebo-20261211--16-44_deepseek-v4.1-flash_commandcode_fx2dycgt/meta.json>) | 胜 | 2p Odas byTeoshebo | 1 vs AI Medium | 24.384 | 43.264 | 21.519 | 46.080 | 92.362 | 498.544 | 510.560 |
| [tvobacam](<output/方岛战争-20261211--16-44_deepseek-v4.1-flash_commandcode_tvobacam/meta.json>) | 负 | 方岛战争 | 1 vs AI Medium | 45.867 | 43.786 | 17.366 | 54.820 | 34.977 | 1587.568 | 1599.504 |
| [futczm65](<output/十字路口6p-20261211--17-23_deepseek-v4.1-flash_commandcode_futczm65/meta.json>) | 胜 | 十字路口6p | 1 vs AI Medium | 35.807 | 32.524 | 21.004 | 46.380 | 77.931 | 531.392 | 542.944 |
| [sa6tbasw](<output/岩浆对峙2p-20261211--17-22_deepseek-v4.1-flash_commandcode_sa6tbasw/meta.json>) | 负 | 岩浆对峙2p | 1 vs AI Medium | 38.440 | 45.073 | 17.794 | 47.040 | 9.532 | 1221.040 | 1231.408 |
| [2q82cc0o](<output/火桥F-20261211--16-45_deepseek-v4.1-flash_commandcode_2q82cc0o/meta.json>) | 胜 | 火桥F | 1 vs AI Medium | 40.683 | 41.648 | 15.100 | 35.420 | 20.480 | 1219.888 | 1233.184 |
| [1jtkfz5c](<output/2p-Mainkheim-byTeoshebo-20261211--16-44_deepseek-v4.1-flash_commandcode_1jtkfz5c/meta.json>) | 负 | 2p Mainkheim byTeoshebo | 1 vs AI Medium | 33.058 | 37.871 | 0.000 | 35.820 | 7.345 | 954.592 | 962.512 |

### DSH + Deepseek V4.1 Flash 1017(opencode-go,high)

#### 总表

WR **37.50%**（9 胜 / 15 负 / 0 平）

| 指标 | 样本数（全部 / IQR） | 平均数（全部 / IQR） | 中位数（全部 / IQR） | IQR（Q1–Q3） | 极大值 | 极小值 |
| --- | --- | --- | --- | --- | --- | --- |
| HOF / 100 ↑ | 24/12 | 50.530/53.841 | 59.660/59.660 | 24.189–76.535 | 92.343 | 4.516 |
| PCOF / 100 ↑ | 24/12 | 46.838/45.537 | 44.551/44.551 | 36.208–57.354 | 82.308 | 19.539 |
| LLCOC / 100 ↑ | 24/12 | 26.791/25.327 | 23.309/23.309 | 14.061–38.380 | 65.504 | 0.000 |
| HLCOC / 100 ↑ | 24/12 | 19.924/20.265 | 19.950/19.950 | 17.545–23.250 | 27.000 | 6.480 |
| RTRA / 100 ↑ | 24/12 | 24.507/23.692 | 23.591/23.591 | 20.638–28.049 | 43.419 | 14.112 |
| 评分窗口（秒） | 24/12 | 1041.843/1021.607 | 1032.944/1032.944 | 841.948–1177.780 | 1575.680 | 668.128 |
| 游戏时长（秒） | 24/12 | 1095.112/1066.727 | 1097.176/1097.176 | 886.924–1230.456 | 1720.480 | 710.304 |

#### 逐局明细

| 对局 ID | 胜负 | 地图 | 对局配置 | HOF | PCOF | LLCOC | HLCOC | RTRA | 评分窗口（秒） | 游戏时长（秒） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [cb0icl1e](<output/火桥F-20261211--20-16_deepseek-v4.1-flash_dsh_cb0icl1e/meta.json>) | 胜 | 火桥F | 1 vs AI Medium | 78.058 | 55.111 | 39.902 | 26.820 | 33.180 | 1408.160 | 1435.712 |
| [8c7hcrku](<output/十字路口6p-20261211--22-41_deepseek-v4.1-flash_dsh_8c7hcrku/meta.json>) | 胜 | 十字路口6p | 1 vs AI Medium | 72.742 | 68.204 | 49.810 | 21.400 | 24.389 | 668.128 | 710.304 |
| [g4jgsjne](<output/火山(去岛)(8p)-20261211--14-16_deepseek-v4.1-flash_dsh_g4jgsjne/meta.json>) | 胜 | 火山(去岛)(8p) | 1 vs AI Medium | 81.041 | 55.638 | 65.504 | 15.320 | 14.112 | 716.352 | 825.008 |
| [8y5xu2er](<output/方岛战争-20261211--20-15_deepseek-v4.1-flash_dsh_8y5xu2er/meta.json>) | 胜 | 方岛战争 | 1 vs AI Medium | 60.208 | 62.503 | 22.370 | 25.140 | 28.682 | 1209.424 | 1235.904 |
| [hgnhrh9a](<output/岩浆岛(去岛)4p-20261211--15-11_deepseek-v4.1-flash_dsh_hgnhrh9a/meta.json>) | 负 | 岩浆岛(去岛)4p | 1 vs AI Medium | 92.343 | 82.308 | 58.484 | 24.720 | 21.466 | 1129.056 | 1149.216 |
| [xtbltu35](<output/火山(去岛)(8p)-20261211--22-42_deepseek-v4.1-flash_dsh_xtbltu35/meta.json>) | 负 | 火山(去岛)(8p) | 1 vs AI Medium | 84.533 | 70.318 | 31.558 | 27.000 | 23.956 | 1343.952 | 1363.424 |
| [o8an7h1w](<output/2p三岔路口-20261211--20-15_deepseek-v4.1-flash_dsh_o8an7h1w/meta.json>) | 胜 | 2p三岔路口 | 1 vs AI Medium | 73.192 | 48.260 | 29.244 | 21.160 | 27.838 | 868.864 | 895.568 |
| [k7nee98o](<output/Whale-(2p)-By-Tstis-20261211--20-15_deepseek-v4.1-flash_dsh_k7nee98o/meta.json>) | 负 | Whale [2p] [By Tstis] | 1 vs AI Medium | 76.027 | 66.504 | 60.409 | 20.100 | 24.113 | 1543.088 | 1565.504 |
| [fkuyfucj](<output/10p环湖绝对平衡-20261211--22-41_deepseek-v4.1-flash_dsh_fkuyfucj/meta.json>) | 负 | 10p环湖绝对平衡 | 1 vs AI Medium | 78.146 | 50.929 | 36.734 | 21.680 | 22.560 | 1154.432 | 1171.584 |
| [62v41qqb](<output/岩浆对峙2p-20261211--14-16_deepseek-v4.1-flash_dsh_62v41qqb/meta.json>) | 胜 | 岩浆对峙2p | 1 vs AI Medium | 73.236 | 49.582 | 18.568 | 12.960 | 25.644 | 1071.968 | 1181.184 |
| [p7h156z9](<output/岩浆岛(去岛)4p-20261211--22-42_deepseek-v4.1-flash_dsh_p7h156z9/meta.json>) | 胜 | 岩浆岛(去岛)4p | 1 vs AI Medium | 30.078 | 38.730 | 14.571 | 22.760 | 43.419 | 986.928 | 1048.704 |
| [tn9lsjvv](<output/2p-Mainkheim-byTeoshebo-20261211--20-15_deepseek-v4.1-flash_dsh_tn9lsjvv/meta.json>) | 负 | 2p Mainkheim byTeoshebo | 1 vs AI Medium | 46.434 | 46.102 | 38.562 | 25.000 | 24.850 | 906.160 | 933.264 |
| [u409f8zn](<output/2p-Odas-byTeoshebo-20261211--20-15_deepseek-v4.1-flash_dsh_u409f8zn/meta.json>) | 负 | 2p Odas byTeoshebo | 1 vs AI Medium | 86.267 | 74.623 | 12.530 | 19.400 | 23.227 | 1298.240 | 1380.432 |
| [dw46623x](<output/2p-Mainkheim-byTeoshebo-20261211--13-31_deepseek-v4.1-flash_dsh_dw46623x/meta.json>) | 胜 | 2p Mainkheim byTeoshebo | 1 vs AI Medium | 24.604 | 41.340 | 21.851 | 15.560 | 32.268 | 1132.160 | 1201.168 |
| [stg2fem8](<output/2p-Odas-byTeoshebo-20261211--13-31_deepseek-v4.1-flash_dsh_stg2fem8/meta.json>) | 负 | 2p Odas byTeoshebo | 1 vs AI Medium | 61.260 | 43.000 | 38.320 | 15.560 | 35.226 | 1094.240 | 1145.648 |
| [ic7zdq09](<output/Remmy-world-(2p)-By-Tstis-20261211--22-41_deepseek-v4.1-flash_dsh_ic7zdq09/meta.json>) | 负 | Remmy world [2p] [By Tstis] | 1 vs AI Medium | 22.943 | 38.251 | 8.108 | 24.740 | 16.951 | 993.920 | 1012.832 |
| [y3oe78i7](<output/Whale-(2p)-By-Tstis-20261211--13-31_deepseek-v4.1-flash_dsh_y3oe78i7/meta.json>) | 胜 | Whale [2p] [By Tstis] | 1 vs AI Medium | 4.516 | 27.419 | 2.721 | 15.700 | 22.201 | 1575.680 | 1720.480 |
| [3k8whwxk](<output/十字路口6p-20261211--14-16_deepseek-v4.1-flash_dsh_3k8whwxk/meta.json>) | 负 | 十字路口6p | 1 vs AI Medium | 30.066 | 38.129 | 24.248 | 19.400 | 19.411 | 742.000 | 813.520 |
| [w7lmajdz](<output/火桥F-20261211--13-32_deepseek-v4.1-flash_dsh_w7lmajdz/meta.json>) | 负 | 火桥F | 1 vs AI Medium | 12.057 | 41.374 | 29.480 | 6.480 | 20.933 | 1167.232 | 1228.640 |
| [gldhj3y9](<output/10p环湖绝对平衡-20261211--14-16_deepseek-v4.1-flash_dsh_gldhj3y9/meta.json>) | 负 | 10p环湖绝对平衡 | 1 vs AI Medium | 9.007 | 30.444 | 17.332 | 19.480 | 14.479 | 786.448 | 872.512 |
| [irq1hxr1](<output/2p三岔路口-20261211--13-31_deepseek-v4.1-flash_dsh_irq1hxr1/meta.json>) | 负 | 2p三岔路口 | 1 vs AI Medium | 59.112 | 24.264 | 2.232 | 19.300 | 19.753 | 860.448 | 891.728 |
| [nfcq5o4h](<output/Remmy-world-(2p)-By-Tstis-20261211--14-16_deepseek-v4.1-flash_dsh_nfcq5o4h/meta.json>) | 负 | Remmy world [2p] [By Tstis] | 1 vs AI Medium | 39.134 | 22.586 | 0.000 | 19.800 | 23.129 | 730.688 | 788.928 |
| [v8xsq0yd](<output/方岛战争-20261211--13-31_deepseek-v4.1-flash_dsh_v8xsq0yd/meta.json>) | 负 | 方岛战争 | 1 vs AI Medium | 7.928 | 28.958 | 19.643 | 18.160 | 30.044 | 893.872 | 941.184 |
| [gg947joy](<output/岩浆对峙2p-20261211--22-41_deepseek-v4.1-flash_dsh_gg947joy/meta.json>) | 负 | 岩浆对峙2p | 1 vs AI Medium | 9.779 | 19.539 | 0.797 | 20.540 | 16.336 | 722.800 | 770.240 |

### RTRA 子项

各列为全部样本的平均扣分 / 中位扣分 / 最大扣分。IDL 为较宽松的增补扣分项，仅对超出宽限期的有效危险区内建造者损失计分。

| 组别 | AR / 50 | SR / 50 | IDL / 100 |
| --- | --- | --- | --- |
| NPC | 28.427 / 31.081 / 42.090 | 26.311 / 32.076 / 45.543 | 0.000 / 0.000 / 0.000 |
| 人类 | 8.734 / 8.049 / 27.522 | 8.296 / 0.000 / 36.640 | 0.000 / 0.000 / 0.000 |
| Pi + Deepseek V4.1 Flash 1017(opencode-go,high) | 23.674 / 22.621 / 38.446 | 21.022 / 24.599 / 44.748 | 0.000 / 0.000 / 0.000 |
| DSH Headless + Deepseek V4.1 Flash 1017(opencode-go,high) | 25.397 / 25.276 / 40.112 | 21.056 / 23.780 / 43.521 | 0.000 / 0.000 / 0.000 |
| Opencodev2 + Deepseek V4.1 Flash 1017(opencode-go,high) | 24.582 / 25.520 / 43.142 | 19.131 / 17.809 / 44.989 | 0.000 / 0.000 / 0.000 |
| Pi + Hy4-flash(opencode-go,high) | 22.603 / 25.036 / 34.414 | 20.061 / 18.456 / 37.783 | 0.000 / 0.000 / 0.000 |
| Pi + Qwen3.8-flash(opencode-go,medium) | 31.563 / 33.264 / 38.719 | 30.639 / 36.194 / 47.110 | 0.000 / 0.000 / 0.000 |
| Commandcode + Deepseek V4.1 Flash 1017(opencode-go,high) | 26.520 / 29.908 / 42.050 | 23.699 / 30.349 / 46.344 | 1.022 / 0.000 / 8.000 |
| DSH + Deepseek V4.1 Flash 1017(opencode-go,high) | 35.212 / 35.532 / 41.270 | 40.281 / 40.559 / 48.136 | 0.000 / 0.000 / 0.000 |
