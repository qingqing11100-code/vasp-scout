# Contributing

欢迎 issue 和 PR，尤其是：

- 新的 OUTCAR 错误标记（请附上脱敏后的相关行，不要上传完整 OUTCAR/POTCAR）
- INCAR 检查规则
- 其他调度系统（Slurm、LSF）的队列输出格式

开发：

```bash
python -m pytest tests/ -q
```

原则：零第三方依赖、只读、不碰用户计算数据。
