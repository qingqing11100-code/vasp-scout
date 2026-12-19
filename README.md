# vasp-scout

轻量、零依赖、**只读**的 VASP 计算巡检工具：一眼看清一批计算哪些收敛了、哪些报错、哪些还在跑，顺带检查 INCAR 常见错误、汇总 PBS 队列。

A lightweight, dependency-free, **read-only** inspector for VASP runs and PBS
queues. It never submits, cancels, or modifies a calculation.

## 为什么做这个 / Why

批量算几十上百个目录时，逐个打开 OUTCAR 看收敛状态很浪费时间；pymatgen
功能强大但依赖重，在集群登录节点上装起来麻烦。vasp-scout 只用 Python
标准库，拷过去就能跑。

## 安装 / Install

```bash
pip install .
# 或者不安装直接跑 / or run without installing:
PYTHONPATH=src python -m vasp_scout --help
```

要求 Python ≥ 3.10，无第三方依赖。

## 用法 / Usage

扫描一个目录下所有计算（递归找 OUTCAR/OSZICAR）：

```bash
vasp-scout scan ~/calculations
vasp-scout scan ~/calculations --status error        # 只看报错的
vasp-scout scan ~/calculations --format json         # 给脚本用
vasp-scout scan ~/calculations --format csv > summary.csv
```

输出示例：

```text
converged                steps=42   E=-123.500000 eV  /home/user/calc/Fe2O3_relax
error                    steps=7    E=-98.120000 eV   /home/user/calc/NiO_static
    error: ZBRENT bracketing error (often a bad ionic step / EDIFFG issue)
running_or_incomplete    steps=15   E=-201.340000 eV  /home/user/calc/Co3O4_relax
    warn:  ISPIN=2 without MAGMOM; default initial moments will be used

converged: 1, error: 1, running_or_incomplete: 1
```

状态含义：

| 状态 | 含义 |
| --- | --- |
| `converged` | OUTCAR 出现 reached required accuracy |
| `finished` | 正常结束（有 timing 信息）但未达离子收敛标准 |
| `running_or_incomplete` | 没有正常结束标记：还在跑，或中途被杀 |
| `error` | 检测到已知错误标记（ZBRENT、EDDDAV 等） |
| `no_output` | 目录里没有 OUTCAR/OSZICAR |

汇总 PBS 队列（把 `qstat -a` 输出存下来或管道传入）：

```bash
qstat -a | vasp-scout qstat
qstat -a | vasp-scout qstat --user alice
```

## INCAR 检查 / INCAR lint

`scan` 会顺带检查每个目录的 INCAR，目前覆盖：

- 没显式设置 ENCUT
- ISMEAR=-5 时又设了 SIGMA；SIGMA 过大（>0.2）
- IBRION 要求弛豫但 NSW=0；IBRION=-1 静态却设 NSW>0
- ISPIN=2 没给 MAGMOM
- LSORBIT 与 ISPIN=2 混用

## 开发 / Development

```bash
python -m pytest tests/ -q
```

## 路线图 / Roadmap

- [ ] vasprun.xml 解析（能带、DOS 摘要）
- [x] 最终最大/RMS 原子力汇报
- [ ] 力收敛曲线导出（max force per ionic step）
- [ ] Slurm `squeue` 输出支持
- [ ] 能量对比表（同组计算相对能量排序）

## 许可证 / License

MIT
