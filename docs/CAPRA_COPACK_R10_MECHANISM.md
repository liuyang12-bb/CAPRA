# R10 固定GPU合约机制实验

不调用Job.step、不推进训练、不commit，不是端到端JCT结果。M1为70个有标签完整布局；M2为4容量×6布局；M3为24个候选状态/布局组合、96个作业transition。节点互换未去重。全部配额由冻结RepairAllocator/ram_slack返回，费用由真实application_costs/transition/evaluate计算。

M1覆盖：
{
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
}

M2：手算见证见预检，以下为实际分配器结果，二者分开记录：
[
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

M3：首次建立布局与稳定后迁移是不同问题。sumrho、预测恢复加权损失及Phi逐候选分开；这些delay未执行，绝不累加为真实恢复时间。完整逐作业费用见M3_transition_costs.csv。全量枚举日志和原CoPack搜索日志用于独立审计；若allocator低于手算可行见证，则先标记节点内分配器候选/启发式限制，不误判分组漏搜。若全枚举有更高Phi而CoPack未找到，再结合pool/top4覆盖判断候选预筛或共享预算问题。
