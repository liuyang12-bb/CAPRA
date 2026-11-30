# CAPRA-CoPack R10 预检

状态：PASS。固定R9起点ca5436c51dd1d4386a780655b46c47ba0ed03f70；R8算法513f17245cb94c1a1c7cf7cdda264588606a2f51。历史文件4828个逐字节保持。

合约/请求batch检查：18通过，错误=[]。2 GPU仅请求字段，实际闭环由Sia选择；固定合约机制使用真实合法2/4 GPU batch路径。

首批机会门槛：{'E1': True, 'E2': True, 'E3': True, 'E4': True}。GPU dry-run每个场景每种引擎只choose一次，无commit/Job.step：

[
  {
    "scenario": "E1",
    "engine": "smart",
    "selected": 24,
    "selected_apps": {
      "aws": {
        "bert": 1,
        "cifar10": 3
      },
      "dgx-ext": {
        "bert": 3,
        "cifar10": 6
      },
      "rtx": {
        "bert": 8,
        "cifar10": 3
      }
    },
    "complementary_pair_count": 45,
    "complete_group_opportunity_count": 2434
  },
  {
    "scenario": "E1",
    "engine": "copack_fast",
    "selected": 24,
    "selected_apps": {
      "aws": {
        "bert": 1,
        "cifar10": 3
      },
      "dgx-ext": {
        "bert": 3,
        "cifar10": 6
      },
      "rtx": {
        "bert": 8,
        "cifar10": 3
      }
    },
    "complementary_pair_count": 45,
    "complete_group_opportunity_count": 2434
  },
  {
    "scenario": "E2",
    "engine": "smart",
    "selected": 24,
    "selected_apps": {
      "aws": {
        "bert": 2,
        "cifar10": 2
      },
      "dgx-ext": {
        "bert": 7,
        "cifar10": 2
      },
      "rtx": {
        "bert": 9,
        "cifar10": 2
      }
    },
    "complementary_pair_count": 36,
    "complete_group_opportunity_count": 2436
  },
  {
    "scenario": "E2",
    "engine": "copack_fast",
    "selected": 24,
    "selected_apps": {
      "aws": {
        "bert": 2,
        "cifar10": 2
      },
      "dgx-ext": {
        "bert": 7,
        "cifar10": 2
      },
      "rtx": {
        "bert": 9,
        "cifar10": 2
      }
    },
    "complementary_pair_count": 36,
    "complete_group_opportunity_count": 2436
  },
  {
    "scenario": "E3",
    "engine": "smart",
    "selected": 24,
    "selected_apps": {
      "aws": {
        "bert": 1,
        "deepspeech2": 3
      },
      "dgx-ext": {
        "bert": 3,
        "deepspeech2": 6
      },
      "rtx": {
        "bert": 8,
        "deepspeech2": 3
      }
    },
    "complementary_pair_count": 45,
    "complete_group_opportunity_count": 2434
  },
  {
    "scenario": "E3",
    "engine": "copack_fast",
    "selected": 24,
    "selected_apps": {
      "aws": {
        "bert": 1,
        "deepspeech2": 3
      },
      "dgx-ext": {
        "bert": 3,
        "deepspeech2": 6
      },
      "rtx": {
        "bert": 8,
        "deepspeech2": 3
      }
    },
    "complementary_pair_count": 45,
    "complete_group_opportunity_count": 2434
  },
  {
    "scenario": "E4",
    "engine": "smart",
    "selected": 24,
    "selected_apps": {
      "aws": {
        "bert": 2,
        "deepspeech2": 2
      },
      "dgx-ext": {
        "bert": 7,
        "deepspeech2": 2
      },
      "rtx": {
        "bert": 9,
        "deepspeech2": 2
      }
    },
    "complementary_pair_count": 36,
    "complete_group_opportunity_count": 2436
  },
  {
    "scenario": "E4",
    "engine": "copack_fast",
    "selected": 24,
    "selected_apps": {
      "aws": {
        "bert": 2,
        "deepspeech2": 2
      },
      "dgx-ext": {
        "bert": 7,
        "deepspeech2": 2
      },
      "rtx": {
        "bert": 9,
        "deepspeech2": 2
      }
    },
    "complementary_pair_count": 36,
    "complete_group_opportunity_count": 2436
  }
]

实际response插值核对的M2可行手算见证（非allocator输出、非JCT）：

[
  {
    "condition": "M2-A",
    "node_cpu": 24,
    "node_ram": 500,
    "layout": "separated",
    "actual_response_sumrho": 4.0,
    "prompt_three_decimal_check": 4.0,
    "difference_from_rounded_prompt": 0.0,
    "note": "Original lower RAM axis is20.83, not exact20.833333; compare prompt witness at its stated three-decimal precision, retain full interpolation value.",
    "allocations": [
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 12.0,
        "ram": 250.0,
        "rho": 1.0
      },
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 12.0,
        "ram": 250.0,
        "rho": 1.0
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      }
    ],
    "meaning": "Feasible manual witness; not RepairAllocator result or JCT"
  },
  {
    "condition": "M2-A",
    "node_cpu": 24,
    "node_ram": 500,
    "layout": "mixed",
    "actual_response_sumrho": 5.0600000000000005,
    "prompt_three_decimal_check": 5.06,
    "difference_from_rounded_prompt": 8.881784197001252e-16,
    "note": "Original lower RAM axis is20.83, not exact20.833333; compare prompt witness at its stated three-decimal precision, retain full interpolation value.",
    "allocations": [
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 20.0,
        "ram": 250.0,
        "rho": 1.53
      },
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 20.0,
        "ram": 250.0,
        "rho": 1.53
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      }
    ],
    "meaning": "Feasible manual witness; not RepairAllocator result or JCT"
  },
  {
    "condition": "M2-B",
    "node_cpu": 24,
    "node_ram": 375,
    "layout": "separated",
    "actual_response_sumrho": 3.3250539956803458,
    "prompt_three_decimal_check": 3.325,
    "difference_from_rounded_prompt": 5.399568034558655e-05,
    "note": "Original lower RAM axis is20.83, not exact20.833333; compare prompt witness at its stated three-decimal precision, retain full interpolation value.",
    "allocations": [
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 12.0,
        "ram": 187.5,
        "rho": 0.6625269978401728
      },
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 12.0,
        "ram": 187.5,
        "rho": 0.6625269978401728
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      }
    ],
    "meaning": "Feasible manual witness; not RepairAllocator result or JCT"
  },
  {
    "condition": "M2-B",
    "node_cpu": 24,
    "node_ram": 375,
    "layout": "mixed",
    "actual_response_sumrho": 5.0600000000000005,
    "prompt_three_decimal_check": 5.06,
    "difference_from_rounded_prompt": 8.881784197001252e-16,
    "note": "Original lower RAM axis is20.83, not exact20.833333; compare prompt witness at its stated three-decimal precision, retain full interpolation value.",
    "allocations": [
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 20.0,
        "ram": 250.0,
        "rho": 1.53
      },
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 20.0,
        "ram": 250.0,
        "rho": 1.53
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      }
    ],
    "meaning": "Feasible manual witness; not RepairAllocator result or JCT"
  },
  {
    "condition": "M2-C",
    "node_cpu": 72,
    "node_ram": 375,
    "layout": "separated",
    "actual_response_sumrho": 5.075137988960883,
    "prompt_three_decimal_check": 5.075,
    "difference_from_rounded_prompt": 0.0001379889608825735,
    "note": "Original lower RAM axis is20.83, not exact20.833333; compare prompt witness at its stated three-decimal precision, retain full interpolation value.",
    "allocations": [
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 36.0,
        "ram": 187.5,
        "rho": 1.5375689944804414
      },
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 36.0,
        "ram": 187.5,
        "rho": 1.5375689944804414
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      }
    ],
    "meaning": "Feasible manual witness; not RepairAllocator result or JCT"
  },
  {
    "condition": "M2-C",
    "node_cpu": 72,
    "node_ram": 375,
    "layout": "mixed",
    "actual_response_sumrho": 6.8,
    "prompt_three_decimal_check": 6.8,
    "difference_from_rounded_prompt": 0.0,
    "note": "Original lower RAM axis is20.83, not exact20.833333; compare prompt witness at its stated three-decimal precision, retain full interpolation value.",
    "allocations": [
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 36.0,
        "ram": 250.0,
        "rho": 2.4
      },
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 36.0,
        "ram": 250.0,
        "rho": 2.4
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      }
    ],
    "meaning": "Feasible manual witness; not RepairAllocator result or JCT"
  },
  {
    "condition": "M2-D",
    "node_cpu": 72,
    "node_ram": 500,
    "layout": "separated",
    "actual_response_sumrho": 6.8,
    "prompt_three_decimal_check": 6.8,
    "difference_from_rounded_prompt": 0.0,
    "note": "Original lower RAM axis is20.83, not exact20.833333; compare prompt witness at its stated three-decimal precision, retain full interpolation value.",
    "allocations": [
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 36.0,
        "ram": 250.0,
        "rho": 2.4
      },
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 36.0,
        "ram": 250.0,
        "rho": 2.4
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      }
    ],
    "meaning": "Feasible manual witness; not RepairAllocator result or JCT"
  },
  {
    "condition": "M2-D",
    "node_cpu": 72,
    "node_ram": 500,
    "layout": "mixed",
    "actual_response_sumrho": 6.8,
    "prompt_three_decimal_check": 6.8,
    "difference_from_rounded_prompt": 0.0,
    "note": "Original lower RAM axis is20.83, not exact20.833333; compare prompt witness at its stated three-decimal precision, retain full interpolation value.",
    "allocations": [
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 36.0,
        "ram": 250.0,
        "rho": 2.4
      },
      {
        "application": "cifar10",
        "gpus": 4,
        "cpu": 36.0,
        "ram": 250.0,
        "rho": 2.4
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      },
      {
        "application": "bert",
        "gpus": 4,
        "cpu": 4.0,
        "ram": 83.32,
        "rho": 1.0
      }
    ],
    "meaning": "Feasible manual witness; not RepairAllocator result or JCT"
  }
]

Original公开模板/映射为模型假设；归一化锚点始终3 CPU/GPU、62.5 GB主机RAM/GPU。低RAM容量46.875不重新归一化。源SHA、全部插值值、应用合法配置、真实GPU合约和逐类型机会见机器可读preflight目录。输入独立核验覆盖所有13份CSV，E5复用E1 seed0，E6保留同一作业集合只改arrival。若formal_gate失败，不得为了胜出改GPU请求、MIP、画像或数据。
