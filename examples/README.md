# 样例说明

`example_lecture.md` 是一份完整的演示源文件（现值、复利、久期这一讲），可以当模板参考，
也可以直接构建出两种产物：

```bash
cd examples

# 知识点总结（4—8 页）
python3 ../scripts/build_notes.py example_lecture.md

# 公式表（2—3 页）
python3 ../scripts/formula_sheet.py example_lecture.md --out-dir 公式表
```

构建产物在 `examples/out/`、`examples/公式表/out/` 与 `examples/.build/`（都是中间产物，可随时删；
`.gitignore` 已排除）。

## 这份样例示范了什么

| 示范点 | 看哪里 |
|---|---|
| 节 / 知识点两级编号 | `## 折现因子` / `### 折现因子的定义与两种读法` |
| 公式 + 行尾一句说明 | 任意 `$$ … $$ {#eq:xx} 说明` |
| 符号表 | 每个核心公式后紧跟的 `符号 / 含义` 表 |
| 交叉引用 | `见式 {{eq:comp}}` |
| 算例不编号 | 没有说明的独立公式 |
| 习题归位 | `:::exercise 习题 · 例 1` |
| 多行推导 | `\begin{aligned}` |
| 附录分页 | `:::pagebreak` + `## 习题索引` + `## 术语表` |

公式框、页眉页脚、术语表不跨页等版式由 `build_notes.py` 统一控制，源文件里不用写任何样式。