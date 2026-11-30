# CAPRA-CoPack R10：资源互补机会实验实际结果

COMPLETE_PASS 37/42，状态{'COMPLETE_PASS': 37, 'CELL_TIMEOUT': 5}。只有全部完整且审计通过才称42格全部完成；部分格总体指标为null。

## 固定合约机制

{
  "M1": {
    "legal_labeled_layouts": 70,
    "exhaustive_best_phi": 5.466666666666667,
    "exhaustive_best_sumrho": 10.8,
    "exhaustive_best_layout": {
      "bert-r10-m1-000": "dgx-ext:0",
      "bert-r10-m1-001": "dgx-ext:0",
      "bert-r10-m1-002": "dgx-ext:0",
      "bert-r10-m1-003": "dgx-ext:1",
      "bert-r10-m1-004": "dgx-ext:1",
      "bert-r10-m1-005": "dgx-ext:1",
      "cifar10-r10-m1-000": "dgx-ext:0",
      "cifar10-r10-m1-001": "dgx-ext:1"
    },
    "optimal_phi_layout_count": 40,
    "pool_feasible_count": 70,
    "pool_count": 70,
    "pool_limit_hit": false,
    "pool_covers_optimal": 40,
    "top4_complete_count": 4,
    "top4_covers_optimal": 4,
    "P_status": "P_COMPLETE",
    "selected": "G",
    "selected_phi": 5.466666666666667,
    "selected_sumrho": 10.8,
    "gap_phi": 0.0,
    "manual_mixed_witness": {
      "cifar10-r10-m1-000": {
        "node": "dgx-ext:0",
        "gpus": 2,
        "cpu": 18,
        "ram": 125,
        "rho": 2.4
      },
      "cifar10-r10-m1-001": {
        "node": "dgx-ext:1",
        "gpus": 2,
        "cpu": 18,
        "ram": 125,
        "rho": 2.4
      },
      "bert-r10-m1-000": {
        "node": "dgx-ext:0",
        "gpus": 2,
        "cpu": 2,
        "ram": 125,
        "rho": 1.0
      },
      "bert-r10-m1-001": {
        "node": "dgx-ext:0",
        "gpus": 2,
        "cpu": 2,
        "ram": 125,
        "rho": 1.0
      },
      "bert-r10-m1-002": {
        "node": "dgx-ext:0",
        "gpus": 2,
        "cpu": 2,
        "ram": 125,
        "rho": 1.0
      },
      "bert-r10-m1-003": {
        "node": "dgx-ext:1",
        "gpus": 2,
        "cpu": 2,
        "ram": 125,
        "rho": 1.0
      },
      "bert-r10-m1-004": {
        "node": "dgx-ext:1",
        "gpus": 2,
        "cpu": 2,
        "ram": 125,
        "rho": 1.0
      },
      "bert-r10-m1-005": {
        "node": "dgx-ext:1",
        "gpus": 2,
        "cpu": 2,
        "ram": 125,
        "rho": 1.0
      }
    },
    "manual_mixed_sumrho": 10.8,
    "proportional_sumrho": 8.0,
    "contexts": "Fresh jobs, true startup costs, H180; no Job.step/commit/GPU stage choose",
    "costs": {
      "cifar10": {
        "aws": 50.0,
        "dgx-ext": 50.0,
        "rtx": 50.0
      },
      "bert": {
        "aws": 120.0,
        "dgx-ext": 120.0,
        "rtx": 120.0
      }
    },
    "source_response_sha256": "23fa463408b32d2697b84d2ea8a562e547222832b9d38a9117a79cfcdfde07b3"
  },
  "M2": [
    {
      "condition": "M2-A",
      "node_cpu": 24,
      "node_ram": 500,
      "layout_count": 6,
      "actual_allocator": {
        "separated": {
          "sumrho": 4.0,
          "Phi": 2.111111111111111,
          "allocations": {
            "cifar10-r10-m2-a-000": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 12.0,
              "ram": 250.0,
              "rho": 1.0
            },
            "cifar10-r10-m2-a-001": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 12.0,
              "ram": 250.0,
              "rho": 1.0
            },
            "bert-r10-m2-a-000": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            },
            "bert-r10-m2-a-001": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            }
          }
        },
        "mixed": {
          "sumrho": 5.0600000000000005,
          "Phi": 2.876666666666667,
          "allocations": {
            "bert-r10-m2-a-000": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            },
            "cifar10-r10-m2-a-000": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 20.0,
              "ram": 250.0,
              "rho": 1.53
            },
            "bert-r10-m2-a-001": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            },
            "cifar10-r10-m2-a-001": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 20.0,
              "ram": 250.0,
              "rho": 1.53
            }
          }
        }
      },
      "exhaustive_best_phi": 2.876666666666667,
      "exhaustive_best_sumrho": 5.0600000000000005
    },
    {
      "condition": "M2-B",
      "node_cpu": 24,
      "node_ram": 375,
      "layout_count": 6,
      "actual_allocator": {
        "separated": {
          "sumrho": 3.3250539956803458,
          "Phi": 1.6236501079913608,
          "allocations": {
            "cifar10-r10-m2-b-000": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 12.0,
              "ram": 187.5,
              "rho": 0.6625269978401728
            },
            "cifar10-r10-m2-b-001": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 12.0,
              "ram": 187.5,
              "rho": 0.6625269978401728
            },
            "bert-r10-m2-b-000": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            },
            "bert-r10-m2-b-001": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            }
          }
        },
        "mixed": {
          "sumrho": 5.0600000000000005,
          "Phi": 2.876666666666667,
          "allocations": {
            "bert-r10-m2-b-000": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            },
            "cifar10-r10-m2-b-000": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 20.0,
              "ram": 250.0,
              "rho": 1.53
            },
            "bert-r10-m2-b-001": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            },
            "cifar10-r10-m2-b-001": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 20.0,
              "ram": 250.0,
              "rho": 1.53
            }
          }
        }
      },
      "exhaustive_best_phi": 2.876666666666667,
      "exhaustive_best_sumrho": 5.0600000000000005
    },
    {
      "condition": "M2-C",
      "node_cpu": 72,
      "node_ram": 375,
      "layout_count": 6,
      "actual_allocator": {
        "separated": {
          "sumrho": 5.075137988960883,
          "Phi": 2.887599658693971,
          "allocations": {
            "cifar10-r10-m2-c-000": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 36.0,
              "ram": 187.5,
              "rho": 1.5375689944804414
            },
            "cifar10-r10-m2-c-001": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 36.0,
              "ram": 187.5,
              "rho": 1.5375689944804414
            },
            "bert-r10-m2-c-000": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            },
            "bert-r10-m2-c-001": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            }
          }
        },
        "mixed": {
          "sumrho": 6.8,
          "Phi": 4.133333333333333,
          "allocations": {
            "bert-r10-m2-c-000": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            },
            "cifar10-r10-m2-c-000": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 36.0,
              "ram": 250.0,
              "rho": 2.4
            },
            "bert-r10-m2-c-001": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            },
            "cifar10-r10-m2-c-001": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 36.0,
              "ram": 250.0,
              "rho": 2.4
            }
          }
        }
      },
      "exhaustive_best_phi": 4.133333333333333,
      "exhaustive_best_sumrho": 6.8
    },
    {
      "condition": "M2-D",
      "node_cpu": 72,
      "node_ram": 500,
      "layout_count": 6,
      "actual_allocator": {
        "separated": {
          "sumrho": 6.8,
          "Phi": 4.133333333333333,
          "allocations": {
            "cifar10-r10-m2-d-000": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 36.0,
              "ram": 250.0,
              "rho": 2.4
            },
            "cifar10-r10-m2-d-001": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 36.0,
              "ram": 250.0,
              "rho": 2.4
            },
            "bert-r10-m2-d-000": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            },
            "bert-r10-m2-d-001": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            }
          }
        },
        "mixed": {
          "sumrho": 6.8,
          "Phi": 4.133333333333333,
          "allocations": {
            "bert-r10-m2-d-000": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            },
            "cifar10-r10-m2-d-000": {
              "node": "dgx-ext:0",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 36.0,
              "ram": 250.0,
              "rho": 2.4
            },
            "bert-r10-m2-d-001": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 4.0,
              "ram": 83.32,
              "rho": 1.0
            },
            "cifar10-r10-m2-d-001": {
              "node": "dgx-ext:1",
              "gpu_type": "dgx-ext",
              "gpus": 4,
              "cpu": 36.0,
              "ram": 250.0,
              "rho": 2.4
            }
          }
        }
      },
      "exhaustive_best_phi": 4.133333333333333,
      "exhaustive_best_sumrho": 6.8
    }
  ]
}

完整70/24布局及M3真实transition见mechanism与中文机制报告；sumrho和Phi不是JCT、实测吞吐或实际恢复。

## 全42格

| index | scenario | workload_seed | method | status | expected | loaded | arrived | completed | censored | mean_jct | p95_jct | p99_jct | makespan | total_recovery |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | E1 | 0 | SIA-SMART-P | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 2187.0125 | 2978.0000 | 3087.2900 | 6386.0000 | 26910.0000 |
| 2 | E1 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 1937.4625 | 2605.4000 | 2909.3800 | 6029.0000 | 26300.0000 |
| 3 | E1 | 0 | CAPRA-CoPack | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 1816.6375 | 2515.1500 | 2785.0000 | 6120.0000 | 28840.0000 |
| 4 | E2 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 2547.4125 | 3508.6500 | 4627.8300 | 7068.0000 | 40180.0000 |
| 5 | E2 | 0 | CAPRA-CoPack | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 2446.1125 | 3666.9500 | 4564.3500 | 6910.0000 | 37690.0000 |
| 6 | E2 | 0 | SIA-SMART-P | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 2718.0250 | 4189.4500 | 5418.7100 | 7127.0000 | 36630.0000 |
| 7 | E3 | 0 | CAPRA-CoPack | CELL_TIMEOUT | 80 | 80 | 80 | 20 | 60 | — | — | — | — | — |
| 8 | E3 | 0 | SIA-SMART-P | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 12014.4375 | 19493.3500 | 20627.8700 | 23318.0000 | 34065.0000 |
| 9 | E3 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 11824.5250 | 18184.7000 | 19943.2000 | 22359.0000 | 33680.0000 |
| 10 | E4 | 0 | SIA-SMART-P | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 6108.3875 | 12333.7500 | 14764.8900 | 15026.0000 | 47365.0000 |
| 11 | E4 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 4965.2250 | 10755.7000 | 13377.6000 | 13951.0000 | 32235.0000 |
| 12 | E4 | 0 | CAPRA-CoPack | CELL_TIMEOUT | 80 | 80 | 80 | 79 | 1 | — | — | — | — | — |
| 13 | E1 | 1 | SIA-SMART-AUX | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 1911.5250 | 2625.5500 | 2930.2000 | 5820.0000 | 25960.0000 |
| 14 | E1 | 1 | CAPRA-CoPack | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 1851.1875 | 2547.8000 | 2617.6000 | 5865.0000 | 29170.0000 |
| 15 | E1 | 1 | SIA-SMART-P | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 2195.3125 | 2908.0000 | 3533.7300 | 6497.0000 | 29190.0000 |
| 16 | E2 | 1 | CAPRA-CoPack | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 2512.2875 | 3588.8500 | 5181.4500 | 6894.0000 | 36370.0000 |
| 17 | E2 | 1 | SIA-SMART-P | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 2704.6500 | 4043.8000 | 5993.6200 | 7133.0000 | 33990.0000 |
| 18 | E2 | 1 | SIA-SMART-AUX | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 2515.9625 | 4040.9500 | 6002.8900 | 7005.0000 | 41190.0000 |
| 19 | E3 | 1 | SIA-SMART-P | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 12786.0750 | 19266.9500 | 20589.6200 | 23703.0000 | 35350.0000 |
| 20 | E3 | 1 | SIA-SMART-AUX | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 11747.3875 | 19134.6500 | 19435.7600 | 22455.0000 | 34585.0000 |
| 21 | E3 | 1 | CAPRA-CoPack | CELL_TIMEOUT | 80 | 80 | 80 | 32 | 48 | — | — | — | — | — |
| 22 | E4 | 1 | SIA-SMART-AUX | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 5260.5125 | 10658.3500 | 11673.1300 | 13937.0000 | 41650.0000 |
| 23 | E4 | 1 | CAPRA-CoPack | CELL_TIMEOUT | 80 | 80 | 80 | 65 | 15 | — | — | — | — | — |
| 24 | E4 | 1 | SIA-SMART-P | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 5324.4375 | 12151.7500 | 12723.3600 | 14755.0000 | 36085.0000 |
| 25 | E1 | 2 | CAPRA-CoPack | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 1871.9875 | 2592.6500 | 2680.6000 | 6128.0000 | 29740.0000 |
| 26 | E1 | 2 | SIA-SMART-P | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 2180.5750 | 3006.0000 | 3222.2600 | 6286.0000 | 27950.0000 |
| 27 | E1 | 2 | SIA-SMART-AUX | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 1912.6250 | 2725.2000 | 2863.0100 | 6055.0000 | 27150.0000 |
| 28 | E2 | 2 | SIA-SMART-P | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 2698.5625 | 3917.7000 | 5024.6700 | 7104.0000 | 36740.0000 |
| 29 | E2 | 2 | SIA-SMART-AUX | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 2542.6750 | 4019.4500 | 5579.9700 | 6982.0000 | 38190.0000 |
| 30 | E2 | 2 | CAPRA-CoPack | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 2413.3500 | 3679.9500 | 4889.8000 | 6704.0000 | 35880.0000 |
| 31 | E3 | 2 | SIA-SMART-AUX | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 11019.9875 | 19243.7000 | 19932.2400 | 22946.0000 | 28415.0000 |
| 32 | E3 | 2 | CAPRA-CoPack | CELL_TIMEOUT | 80 | 80 | 80 | 22 | 58 | — | — | — | — | — |
| 33 | E3 | 2 | SIA-SMART-P | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 11763.6750 | 19974.5500 | 20479.6400 | 23420.0000 | 30970.0000 |
| 34 | E4 | 2 | CAPRA-CoPack | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 5002.0500 | 10765.4000 | 13083.4400 | 13602.0000 | 34065.0000 |
| 35 | E4 | 2 | SIA-SMART-P | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 5218.2500 | 12701.2000 | 14239.7700 | 14600.0000 | 33165.0000 |
| 36 | E4 | 2 | SIA-SMART-AUX | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 4888.4250 | 11380.8000 | 13342.7200 | 14136.0000 | 32875.0000 |
| 37 | E5 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 1368.8625 | 2285.0000 | 2707.5700 | 5611.0000 | 28170.0000 |
| 38 | E5 | 0 | CAPRA-CoPack | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 1342.4250 | 2253.2500 | 2424.8100 | 5817.0000 | 27290.0000 |
| 39 | E5 | 0 | SIA-SMART-P | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 1368.8625 | 2285.0000 | 2707.5700 | 5611.0000 | 28170.0000 |
| 40 | E6 | 0 | CAPRA-CoPack | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 701.8875 | 982.0000 | 982.0000 | 46582.0000 | 25200.0000 |
| 41 | E6 | 0 | SIA-SMART-P | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 801.5000 | 982.0000 | 982.0000 | 46582.0000 | 25200.0000 |
| 42 | E6 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 80 | 80 | 80 | 80 | 0 | 718.2500 | 982.0000 | 982.0000 | 46582.0000 | 25200.0000 |


## 配对性能

| scenario | seed | baseline | method | role | pair_status | baseline_mean_jct | method_mean_jct | improvement_pct | baseline_p95_jct | method_p95_jct | baseline_p99_jct | method_p99_jct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | 0 | SIA-SMART-P | SIA-SMART-AUX | MAIN | COMPLETE_PASS | 2187.0125 | 1937.4625 | 11.4105 | 2978.0000 | 2605.4000 | 3087.2900 | 2909.3800 |
| E1 | 0 | SIA-SMART-P | CAPRA-CoPack | MAIN | COMPLETE_PASS | 2187.0125 | 1816.6375 | 16.9352 | 2978.0000 | 2515.1500 | 3087.2900 | 2785.0000 |
| E1 | 0 | SIA-SMART-AUX | CAPRA-CoPack | MAIN | COMPLETE_PASS | 1937.4625 | 1816.6375 | 6.2362 | 2605.4000 | 2515.1500 | 2909.3800 | 2785.0000 |
| E1 | 1 | SIA-SMART-P | SIA-SMART-AUX | MAIN | COMPLETE_PASS | 2195.3125 | 1911.5250 | 12.9270 | 2908.0000 | 2625.5500 | 3533.7300 | 2930.2000 |
| E1 | 1 | SIA-SMART-P | CAPRA-CoPack | MAIN | COMPLETE_PASS | 2195.3125 | 1851.1875 | 15.6754 | 2908.0000 | 2547.8000 | 3533.7300 | 2617.6000 |
| E1 | 1 | SIA-SMART-AUX | CAPRA-CoPack | MAIN | COMPLETE_PASS | 1911.5250 | 1851.1875 | 3.1565 | 2625.5500 | 2547.8000 | 2930.2000 | 2617.6000 |
| E1 | 2 | SIA-SMART-P | SIA-SMART-AUX | MAIN | COMPLETE_PASS | 2180.5750 | 1912.6250 | 12.2880 | 3006.0000 | 2725.2000 | 3222.2600 | 2863.0100 |
| E1 | 2 | SIA-SMART-P | CAPRA-CoPack | MAIN | COMPLETE_PASS | 2180.5750 | 1871.9875 | 14.1517 | 3006.0000 | 2592.6500 | 3222.2600 | 2680.6000 |
| E1 | 2 | SIA-SMART-AUX | CAPRA-CoPack | MAIN | COMPLETE_PASS | 1912.6250 | 1871.9875 | 2.1247 | 2725.2000 | 2592.6500 | 2863.0100 | 2680.6000 |
| E2 | 0 | SIA-SMART-P | SIA-SMART-AUX | MAIN | COMPLETE_PASS | 2718.0250 | 2547.4125 | 6.2771 | 4189.4500 | 3508.6500 | 5418.7100 | 4627.8300 |
| E2 | 0 | SIA-SMART-P | CAPRA-CoPack | MAIN | COMPLETE_PASS | 2718.0250 | 2446.1125 | 10.0040 | 4189.4500 | 3666.9500 | 5418.7100 | 4564.3500 |
| E2 | 0 | SIA-SMART-AUX | CAPRA-CoPack | MAIN | COMPLETE_PASS | 2547.4125 | 2446.1125 | 3.9766 | 3508.6500 | 3666.9500 | 4627.8300 | 4564.3500 |
| E2 | 1 | SIA-SMART-P | SIA-SMART-AUX | MAIN | COMPLETE_PASS | 2704.6500 | 2515.9625 | 6.9764 | 4043.8000 | 4040.9500 | 5993.6200 | 6002.8900 |
| E2 | 1 | SIA-SMART-P | CAPRA-CoPack | MAIN | COMPLETE_PASS | 2704.6500 | 2512.2875 | 7.1123 | 4043.8000 | 3588.8500 | 5993.6200 | 5181.4500 |
| E2 | 1 | SIA-SMART-AUX | CAPRA-CoPack | MAIN | COMPLETE_PASS | 2515.9625 | 2512.2875 | 0.1461 | 4040.9500 | 3588.8500 | 6002.8900 | 5181.4500 |
| E2 | 2 | SIA-SMART-P | SIA-SMART-AUX | MAIN | COMPLETE_PASS | 2698.5625 | 2542.6750 | 5.7767 | 3917.7000 | 4019.4500 | 5024.6700 | 5579.9700 |
| E2 | 2 | SIA-SMART-P | CAPRA-CoPack | MAIN | COMPLETE_PASS | 2698.5625 | 2413.3500 | 10.5691 | 3917.7000 | 3679.9500 | 5024.6700 | 4889.8000 |
| E2 | 2 | SIA-SMART-AUX | CAPRA-CoPack | MAIN | COMPLETE_PASS | 2542.6750 | 2413.3500 | 5.0862 | 4019.4500 | 3679.9500 | 5579.9700 | 4889.8000 |
| E3 | 0 | SIA-SMART-P | SIA-SMART-AUX | MAIN | COMPLETE_PASS | 12014.4375 | 11824.5250 | 1.5807 | 19493.3500 | 18184.7000 | 20627.8700 | 19943.2000 |
| E3 | 0 | SIA-SMART-P | CAPRA-CoPack | MAIN | INCOMPLETE_PAIR | 12014.4375 | — | — | 19493.3500 | — | 20627.8700 | — |
| E3 | 0 | SIA-SMART-AUX | CAPRA-CoPack | MAIN | INCOMPLETE_PAIR | 11824.5250 | — | — | 18184.7000 | — | 19943.2000 | — |
| E3 | 1 | SIA-SMART-P | SIA-SMART-AUX | MAIN | COMPLETE_PASS | 12786.0750 | 11747.3875 | 8.1236 | 19266.9500 | 19134.6500 | 20589.6200 | 19435.7600 |
| E3 | 1 | SIA-SMART-P | CAPRA-CoPack | MAIN | INCOMPLETE_PAIR | 12786.0750 | — | — | 19266.9500 | — | 20589.6200 | — |
| E3 | 1 | SIA-SMART-AUX | CAPRA-CoPack | MAIN | INCOMPLETE_PAIR | 11747.3875 | — | — | 19134.6500 | — | 19435.7600 | — |
| E3 | 2 | SIA-SMART-P | SIA-SMART-AUX | MAIN | COMPLETE_PASS | 11763.6750 | 11019.9875 | 6.3219 | 19974.5500 | 19243.7000 | 20479.6400 | 19932.2400 |
| E3 | 2 | SIA-SMART-P | CAPRA-CoPack | MAIN | INCOMPLETE_PAIR | 11763.6750 | — | — | 19974.5500 | — | 20479.6400 | — |
| E3 | 2 | SIA-SMART-AUX | CAPRA-CoPack | MAIN | INCOMPLETE_PAIR | 11019.9875 | — | — | 19243.7000 | — | 19932.2400 | — |
| E4 | 0 | SIA-SMART-P | SIA-SMART-AUX | MAIN | COMPLETE_PASS | 6108.3875 | 4965.2250 | 18.7146 | 12333.7500 | 10755.7000 | 14764.8900 | 13377.6000 |
| E4 | 0 | SIA-SMART-P | CAPRA-CoPack | MAIN | INCOMPLETE_PAIR | 6108.3875 | — | — | 12333.7500 | — | 14764.8900 | — |
| E4 | 0 | SIA-SMART-AUX | CAPRA-CoPack | MAIN | INCOMPLETE_PAIR | 4965.2250 | — | — | 10755.7000 | — | 13377.6000 | — |
| E4 | 1 | SIA-SMART-P | SIA-SMART-AUX | MAIN | COMPLETE_PASS | 5324.4375 | 5260.5125 | 1.2006 | 12151.7500 | 10658.3500 | 12723.3600 | 11673.1300 |
| E4 | 1 | SIA-SMART-P | CAPRA-CoPack | MAIN | INCOMPLETE_PAIR | 5324.4375 | — | — | 12151.7500 | — | 12723.3600 | — |
| E4 | 1 | SIA-SMART-AUX | CAPRA-CoPack | MAIN | INCOMPLETE_PAIR | 5260.5125 | — | — | 10658.3500 | — | 11673.1300 | — |
| E4 | 2 | SIA-SMART-P | SIA-SMART-AUX | MAIN | COMPLETE_PASS | 5218.2500 | 4888.4250 | 6.3206 | 12701.2000 | 11380.8000 | 14239.7700 | 13342.7200 |
| E4 | 2 | SIA-SMART-P | CAPRA-CoPack | MAIN | COMPLETE_PASS | 5218.2500 | 5002.0500 | 4.1432 | 12701.2000 | 10765.4000 | 14239.7700 | 13083.4400 |
| E4 | 2 | SIA-SMART-AUX | CAPRA-CoPack | MAIN | COMPLETE_PASS | 4888.4250 | 5002.0500 | -2.3244 | 11380.8000 | 10765.4000 | 13342.7200 | 13083.4400 |
| E5 | 0 | SIA-SMART-P | SIA-SMART-AUX | BOUNDARY | COMPLETE_PASS | 1368.8625 | 1368.8625 | 0.0000 | 2285.0000 | 2285.0000 | 2707.5700 | 2707.5700 |
| E5 | 0 | SIA-SMART-P | CAPRA-CoPack | BOUNDARY | COMPLETE_PASS | 1368.8625 | 1342.4250 | 1.9313 | 2285.0000 | 2253.2500 | 2707.5700 | 2424.8100 |
| E5 | 0 | SIA-SMART-AUX | CAPRA-CoPack | BOUNDARY | COMPLETE_PASS | 1368.8625 | 1342.4250 | 1.9313 | 2285.0000 | 2253.2500 | 2707.5700 | 2424.8100 |
| E6 | 0 | SIA-SMART-P | SIA-SMART-AUX | BOUNDARY | COMPLETE_PASS | 801.5000 | 718.2500 | 10.3868 | 982.0000 | 982.0000 | 982.0000 | 982.0000 |
| E6 | 0 | SIA-SMART-P | CAPRA-CoPack | BOUNDARY | COMPLETE_PASS | 801.5000 | 701.8875 | 12.4283 | 982.0000 | 982.0000 | 982.0000 | 982.0000 |
| E6 | 0 | SIA-SMART-AUX | CAPRA-CoPack | BOUNDARY | COMPLETE_PASS | 718.2500 | 701.8875 | 2.2781 | 982.0000 | 982.0000 | 982.0000 | 982.0000 |


## 场景、资源族和整体

| group | baseline | method | coverage | planned | conditional | conditional_reduction_pct | planned_reduction_pct | wins | ties | losses |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ALL_MAIN | SIA-SMART-P | SIA-SMART-AUX | 12 | 12 | True | 8.2855 | — | 12 | 0 | 0 |
| CPU_FAMILY | SIA-SMART-P | SIA-SMART-AUX | 6 | 6 | False | 9.3251 | 9.3251 | 6 | 0 | 0 |
| RAM_FAMILY | SIA-SMART-P | SIA-SMART-AUX | 6 | 6 | False | 7.2340 | 7.2340 | 6 | 0 | 0 |
| E1 | SIA-SMART-P | SIA-SMART-AUX | 3 | 3 | False | 12.2107 | 12.2107 | 3 | 0 | 0 |
| E2 | SIA-SMART-P | SIA-SMART-AUX | 3 | 3 | False | 6.3447 | 6.3447 | 3 | 0 | 0 |
| E3 | SIA-SMART-P | SIA-SMART-AUX | 3 | 3 | False | 5.3819 | 5.3819 | 3 | 0 | 0 |
| E4 | SIA-SMART-P | SIA-SMART-AUX | 3 | 3 | False | 9.0498 | 9.0498 | 3 | 0 | 0 |
| ALL_MAIN | SIA-SMART-P | CAPRA-CoPack | 7 | 12 | True | 11.3312 | — | 7 | 0 | 0 |
| CPU_FAMILY | SIA-SMART-P | CAPRA-CoPack | 6 | 6 | False | 12.4757 | 12.4757 | 6 | 0 | 0 |
| RAM_FAMILY | SIA-SMART-P | CAPRA-CoPack | 1 | 6 | True | 4.1432 | — | 1 | 0 | 0 |
| E1 | SIA-SMART-P | CAPRA-CoPack | 3 | 3 | False | 15.5951 | 15.5951 | 3 | 0 | 0 |
| E2 | SIA-SMART-P | CAPRA-CoPack | 3 | 3 | False | 9.2410 | 9.2410 | 3 | 0 | 0 |
| E3 | SIA-SMART-P | CAPRA-CoPack | 0 | 3 | True | — | — | 0 | 0 | 0 |
| E4 | SIA-SMART-P | CAPRA-CoPack | 1 | 3 | True | 4.1432 | — | 1 | 0 | 0 |
| ALL_MAIN | SIA-SMART-AUX | CAPRA-CoPack | 7 | 12 | True | 2.6667 | — | 6 | 0 | 1 |
| CPU_FAMILY | SIA-SMART-AUX | CAPRA-CoPack | 6 | 6 | False | 3.4746 | 3.4746 | 6 | 0 | 0 |
| RAM_FAMILY | SIA-SMART-AUX | CAPRA-CoPack | 1 | 6 | True | -2.3244 | — | 0 | 0 | 1 |
| E1 | SIA-SMART-AUX | CAPRA-CoPack | 3 | 3 | False | 3.8551 | 3.8551 | 3 | 0 | 0 |
| E2 | SIA-SMART-AUX | CAPRA-CoPack | 3 | 3 | False | 3.0925 | 3.0925 | 3 | 0 | 0 |
| E3 | SIA-SMART-AUX | CAPRA-CoPack | 0 | 3 | True | — | — | 0 | 0 | 0 |
| E4 | SIA-SMART-AUX | CAPRA-CoPack | 1 | 3 | True | -2.3244 | — | 0 | 0 | 1 |

{
  "SIA-SMART-P -> SIA-SMART-AUX": {
    "coverage": 12,
    "planned": 12,
    "conditional": true,
    "conditional_geometric_speedup": 1.090340366995097,
    "conditional_reduction_pct": 8.285519800029862,
    "planned_geometric_speedup": null,
    "planned_reduction_pct": null,
    "wins": 12,
    "ties": 0,
    "losses": 0,
    "worst_improvement_pct": 1.2005963071216477,
    "bootstrap": null,
    "complete_planned_three_method_main_matrix": false
  },
  "SIA-SMART-P -> CAPRA-CoPack": {
    "coverage": 7,
    "planned": 12,
    "conditional": true,
    "conditional_geometric_speedup": 1.1277926406968268,
    "conditional_reduction_pct": 11.331217821909878,
    "planned_geometric_speedup": null,
    "planned_reduction_pct": null,
    "wins": 7,
    "ties": 0,
    "losses": 0,
    "worst_improvement_pct": 4.143151439658886,
    "bootstrap": null,
    "complete_planned_three_method_main_matrix": false
  },
  "SIA-SMART-AUX -> CAPRA-CoPack": {
    "coverage": 7,
    "planned": 12,
    "conditional": true,
    "conditional_geometric_speedup": 1.0273978718200645,
    "conditional_reduction_pct": 2.666724603149939,
    "planned_geometric_speedup": null,
    "planned_reduction_pct": null,
    "wins": 6,
    "ties": 0,
    "losses": 1,
    "worst_improvement_pct": -2.32436827812639,
    "bootstrap": null,
    "complete_planned_three_method_main_matrix": false
  }
}

主统计单位为4场景×3批内顺序/命名seed，runtime随机数固定0；同CSV的job/round不是独立重复。仅主36格全部PASS才生成完整12实例bootstrap（场景分层、分析seed20261130、10000次）；否则计划总值留空、子集结果明确条件性。E5/E6不混入主汇总。

## 机会与开销

| scenario | seed | method | qualification | profile_complementary_type_rounds | profile_complementary_pair_instances | full_complementary_group_instances | P_wins | G_wins | decision_P95 | decision_max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | 0 | SIA-SMART-P | COMPLETE_PASS | 108 | 3451 | 699219 | 0 | 0 | 0.3684 | 0.5292 |
| E1 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 94 | 2539 | 573859 | 0 | 0 | 0.4268 | 0.4836 |
| E1 | 0 | CAPRA-CoPack | COMPLETE_PASS | 94 | 2452 | 478798 | 8 | 95 | 2.2016 | 2.7125 |
| E2 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 169 | 2439 | 145892 | 0 | 0 | 0.4591 | 0.5450 |
| E2 | 0 | CAPRA-CoPack | COMPLETE_PASS | 155 | 2487 | 108238 | 5 | 111 | 2.3048 | 2.5628 |
| E2 | 0 | SIA-SMART-P | COMPLETE_PASS | 153 | 3006 | 249646 | 0 | 0 | 0.4161 | 0.5133 |
| E3 | 0 | CAPRA-CoPack | CELL_TIMEOUT | 84 | 1544 | 276282 | 7 | 200 | 2.2084 | 2.8845 |
| E3 | 0 | SIA-SMART-P | COMPLETE_PASS | 242 | 6015 | 773758 | 0 | 0 | 0.3511 | 0.4374 |
| E3 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 267 | 6340 | 1216334 | 0 | 0 | 0.4365 | 0.6082 |
| E4 | 0 | SIA-SMART-P | COMPLETE_PASS | 338 | 6072 | 361459 | 0 | 0 | 0.4092 | 0.4904 |
| E4 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 233 | 5500 | 604653 | 0 | 0 | 0.4331 | 0.5369 |
| E4 | 0 | CAPRA-CoPack | CELL_TIMEOUT | 274 | 6332 | 473317 | 13 | 215 | 2.1959 | 2.5473 |
| E1 | 1 | SIA-SMART-AUX | COMPLETE_PASS | 87 | 2417 | 505591 | 0 | 0 | 0.4131 | 0.4788 |
| E1 | 1 | CAPRA-CoPack | COMPLETE_PASS | 98 | 2713 | 595927 | 10 | 88 | 2.2727 | 2.4854 |
| E1 | 1 | SIA-SMART-P | COMPLETE_PASS | 127 | 3601 | 832735 | 0 | 0 | 0.3877 | 0.4699 |
| E2 | 1 | CAPRA-CoPack | COMPLETE_PASS | 159 | 2674 | 110618 | 8 | 107 | 2.2669 | 2.6050 |
| E2 | 1 | SIA-SMART-P | COMPLETE_PASS | 144 | 3263 | 186663 | 0 | 0 | 0.3868 | 0.4909 |
| E2 | 1 | SIA-SMART-AUX | COMPLETE_PASS | 136 | 2298 | 104961 | 0 | 0 | 0.4881 | 0.5730 |
| E3 | 1 | SIA-SMART-P | COMPLETE_PASS | 263 | 4907 | 874500 | 0 | 0 | 0.3657 | 0.5411 |
| E3 | 1 | SIA-SMART-AUX | COMPLETE_PASS | 289 | 5987 | 698846 | 0 | 0 | 0.4495 | 0.5757 |
| E3 | 1 | CAPRA-CoPack | CELL_TIMEOUT | 148 | 2558 | 378242 | 9 | 205 | 2.1043 | 2.6344 |
| E4 | 1 | SIA-SMART-AUX | COMPLETE_PASS | 287 | 6635 | 546711 | 0 | 0 | 0.4611 | 0.5608 |
| E4 | 1 | CAPRA-CoPack | CELL_TIMEOUT | 274 | 6533 | 546856 | 20 | 165 | 2.4594 | 2.9058 |
| E4 | 1 | SIA-SMART-P | COMPLETE_PASS | 265 | 5981 | 545375 | 0 | 0 | 0.3899 | 0.7508 |
| E1 | 2 | CAPRA-CoPack | COMPLETE_PASS | 85 | 2347 | 453303 | 7 | 96 | 2.3854 | 2.7979 |
| E1 | 2 | SIA-SMART-P | COMPLETE_PASS | 110 | 3387 | 712213 | 0 | 0 | 0.3658 | 0.4728 |
| E1 | 2 | SIA-SMART-AUX | COMPLETE_PASS | 94 | 2709 | 641762 | 0 | 0 | 0.4588 | 0.6156 |
| E2 | 2 | SIA-SMART-P | COMPLETE_PASS | 166 | 2538 | 192748 | 0 | 0 | 0.4372 | 0.6270 |
| E2 | 2 | SIA-SMART-AUX | COMPLETE_PASS | 166 | 2498 | 131070 | 0 | 0 | 0.4844 | 0.6514 |
| E2 | 2 | CAPRA-CoPack | COMPLETE_PASS | 166 | 2183 | 118725 | 6 | 106 | 2.1632 | 2.4734 |
| E3 | 2 | SIA-SMART-AUX | COMPLETE_PASS | 187 | 4977 | 454323 | 0 | 0 | 0.4348 | 0.5611 |
| E3 | 2 | CAPRA-CoPack | CELL_TIMEOUT | 100 | 1804 | 290886 | 10 | 181 | 2.2712 | 2.5851 |
| E3 | 2 | SIA-SMART-P | COMPLETE_PASS | 252 | 5243 | 366677 | 0 | 0 | 0.3442 | 0.5182 |
| E4 | 2 | CAPRA-CoPack | COMPLETE_PASS | 247 | 6025 | 401910 | 18 | 209 | 2.2326 | 2.5979 |
| E4 | 2 | SIA-SMART-P | COMPLETE_PASS | 235 | 5043 | 330271 | 0 | 0 | 0.3818 | 0.4625 |
| E4 | 2 | SIA-SMART-AUX | COMPLETE_PASS | 203 | 5057 | 635155 | 0 | 0 | 0.4329 | 0.4897 |
| E5 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 0 | 0 | 0 | 0 | 0 | 0.3754 | 0.4605 |
| E5 | 0 | CAPRA-CoPack | COMPLETE_PASS | 0 | 0 | 0 | 1 | 96 | 1.8582 | 2.3847 |
| E5 | 0 | SIA-SMART-P | COMPLETE_PASS | 0 | 0 | 0 | 0 | 0 | 0.3178 | 0.3936 |
| E6 | 0 | CAPRA-CoPack | COMPLETE_PASS | 100 | 400 | 960 | 0 | 340 | 0.1639 | 0.2242 |
| E6 | 0 | SIA-SMART-P | COMPLETE_PASS | 140 | 560 | 1120 | 0 | 0 | 0.1262 | 0.1791 |
| E6 | 0 | SIA-SMART-AUX | COMPLETE_PASS | 100 | 400 | 960 | 0 | 0 | 0.1287 | 0.2287 |


每轮每类型真实selected合约、锁、可行异类对/完整组、画像正响应见各格独立审计下opportunity.jsonl.gz。实际资源持有active与兼容候选队列分开。原G/P成员、物理映射、配额和rho同列保存；资源占用CSV是模拟配额比例，不是硬件CPU/SM利用率。

CPU/RAM条件响应按实际训练片段统计，application_resource_response.csv的*_actual_training_seconds为秒，条件delta_rho积分另列；R9继承summary中同名seconds字段原为训练时间归一化比率，main_results已明确换回实际秒。RAM配额变化不自动代表RAM加速。Original公开模板映射、固定锚点3/62.5；低RAM46.875未重新归一化。

## 归因与个体

Smart-P/AUX使用SmartGpuStage，CoPack保留fast GpuStage，完整系统差异不能全部归于P。固定GPU合约机制负责隔离放置与配额；首次建立互补布局与稳定后迁移的真实代价不同。局部Phi不保证未来GPU/batch、恢复或JCT不退化。

| case | scenario | seed | job | application | baseline_JCT | method_JCT | delta_JCT | delta_waiting | delta_training | delta_recovery |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| worst | E1 | 0 | bert-r10-e1-s0-036 | bert | 1266.0000 | 1604.0000 | 338.0000 | -60.0000 | 158.0000 | 240.0000 |
| best | E1 | 0 | cifar10-r10-e1-s0-006 | cifar10 | 2697.0000 | 772.0000 | -1925.0000 | 0.0000 | -1575.0000 | -350.0000 |
| worst | E1 | 1 | bert-r10-e1-s1-022 | bert | 2005.0000 | 2545.0000 | 540.0000 | 60.0000 | 0.0000 | 480.0000 |
| best | E1 | 1 | bert-r10-e1-s1-017 | bert | 4808.0000 | 2605.0000 | -2203.0000 | -1500.0000 | 137.0000 | -840.0000 |
| worst | E1 | 2 | bert-r10-e1-s2-023 | bert | 1885.0000 | 2365.0000 | 480.0000 | 240.0000 | 0.0000 | 240.0000 |
| best | E1 | 2 | cifar10-r10-e1-s2-009 | cifar10 | 3006.0000 | 1011.0000 | -1995.0000 | 0.0000 | -1895.0000 | -100.0000 |
| worst | E2 | 0 | bert-r10-e2-s0-007 | bert | 1711.0000 | 3666.0000 | 1955.0000 | 0.0000 | 1475.0000 | 480.0000 |
| best | E2 | 0 | bert-r10-e2-s0-008 | bert | 5408.0000 | 1879.0000 | -3529.0000 | 0.0000 | -2689.0000 | -840.0000 |
| worst | E2 | 1 | bert-r10-e2-s1-031 | bert | 2455.0000 | 4589.0000 | 2134.0000 | 0.0000 | 1654.0000 | 480.0000 |
| best | E2 | 1 | bert-r10-e2-s1-000 | bert | 6011.0000 | 1879.0000 | -4132.0000 | 0.0000 | -3532.0000 | -600.0000 |
| worst | E2 | 2 | bert-r10-e2-s2-027 | bert | 2845.0000 | 5111.0000 | 2266.0000 | -120.0000 | 2026.0000 | 360.0000 |
| best | E2 | 2 | bert-r10-e2-s2-012 | bert | 4854.0000 | 1879.0000 | -2975.0000 | 0.0000 | -2495.0000 | -480.0000 |
| worst | E4 | 2 | bert-r10-e4-s2-042 | bert | 1885.0000 | 7465.0000 | 5580.0000 | 4740.0000 | 0.0000 | 840.0000 |
| best | E4 | 2 | bert-r10-e4-s2-038 | bert | 11583.0000 | 6025.0000 | -5558.0000 | -5700.0000 | 862.0000 | -720.0000 |
| worst | E5 | 0 | bert-r10-e1-s0-017 | bert | 1712.0000 | 2250.0000 | 538.0000 | 0.0000 | 298.0000 | 240.0000 |
| best | E5 | 0 | bert-r10-e1-s0-006 | bert | 2418.0000 | 1879.0000 | -539.0000 | 0.0000 | -179.0000 | -360.0000 |
| worst | E6 | 0 | bert-r10-e1-s0-000 | bert | 982.0000 | 982.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| best | E6 | 0 | cifar10-r10-e1-s0-004 | cifar10 | 621.0000 | 421.0000 | -200.0000 | 0.0000 | -200.0000 | 0.0000 |


每实例仅按预定差值选最好/最差，轨迹来自既有日志，不追加优化回放。P95/P99均完整披露，80作业P99受少数最慢作业影响。

## 边界与限制

E1/E2仅改组成；E3/E4仅改组成。CPU组与RAM组同时改变应用和RAM容量，非单因素比较。E5与E1引用同一CSV，容量提高到9 CPU/GPU；E6保留E1作业集合只变arrival。两者仅边界诊断，各自同输入内比较，E6原始JCT不与E1跨输入比较。按机会强弱、真实直接CPU/RAM收益、纯节点迁移和GPU轨迹解释，不以P采用率或必须赢决定继续。

本轮是受控合成资源互补/算法冻结后的机制评估，非生产trace、严格holdout或新硬件实测。GL、外部新基线、画像改动和算法优化均未运行。

## 版本、预算与复现

R9基线ca5436c51dd1d4386a780655b46c47ba0ed03f70；R8算法513f17245cb94c1a1c7cf7cdda264588606a2f51；实际执行源码见freeze_receipt，最终交付提交和远端HEAD另记避免自引用。时间账本：{"preparation_elapsed_seconds": 2217.2047603, "phase01_wall_seconds": 1481.969, "command_seconds_by_kind": {"formal_audit": 1503.7789999999932, "formal_simulation": 8481.045999999998, "phase01_mechanism": 9.233999999999924, "phase01_mechanism_audit": 2.25, "phase01_preflight": 51.952999999999975, "phase01_smoke_audit": 7.9529999999999745, "phase01_smoke_simulation": 65.5619999999999, "phase01_targeted_validation": 1.594000000000051, "prepare_inputs": 0.625}, "analysis_worker_seconds": 191.125, "task_elapsed_seconds": 12403.954760300001, "formal_elapsed_seconds": 10186.75, "nested_time_note": "Validation mainly inside preparation; audit inside logical-cell600s and formal window; final analysis/closure inside formal/task. Do not sum nested clocks."}。所有attempt保留，正常超时/负收益/低P不重试。

准备校验：`.venv/Scripts/python.exe -X utf8 -B scripts/prepare_copack_opportunity_r10.py --check`。冻结核对：`.venv/Scripts/python.exe -X utf8 -B scripts/freeze_copack_opportunity_r10.py --check`。实际运行：`.venv/Scripts/python.exe -X utf8 -B scripts/run_copack_opportunity_r10.py --manifest configs/experiment_manifest_copack_opportunity_r10.json`。原预算内续批加`--resume`，只继续未启动格，不从round恢复，不重跑已通过/部分格，不开启新窗口。只读核验：`.venv/Scripts/python.exe -X utf8 -B scripts/verify_copack_opportunity_r10.py`。缺口与原因见remaining_cells.json，后续新尝试须明确政策并保留旧时间。


## 证据解释补充

优先阅读[九项问题的证据解释与限制](CAPRA_COPACK_R10_INTERPRETATION.md)，其中分开CPU/RAM、AUX/P、删失、恢复与长尾，并链接全部配对极值和资源供给诊断。
