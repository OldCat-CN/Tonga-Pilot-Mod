# Collection 目录

这里维护经过整理的 Mod 推荐组合，**不存放安装包**。English: [README.en.md](README.en.md)

每个 collection 使用一个独立目录：

```text
collections/<collection-id>/collection.json
```

- 目录名必须与清单中的 `id` 一致。
- 从 [`templates/collection.json`](../templates/collection.json) 开始；模板只展示结构，发布前必须替换示例值。
- `target` 只能是 `client` 或 `server`，成员安装物的目标必须与之一致。
- `members` 必须写出具体的 Mod、安装物和版本约束，不能只写 Mod 名称。
- Mod 的 `attachments` 是非安装资料，不能作为 Collection 成员，也不因加入某个 Mod 而自动纳入组合。
- collection 是自包含的推荐集合：成员所需的依赖也必须列入 `members`。
- 如果提供 `order`，必须恰好列出每个成员一次，并且符合成员声明的 `loadAfter`、`loadBefore`。
- `compatibility` 必须写明实际测试过的游戏数据版本、启动器范围和相应加载工具版本；客户端组合必须写明 Frosty 版本。
- 所有成员必须能由当前目录中的清单满足版本约束，并且不能包含互相声明为硬互斥的成员。
- collection 是经过整理的推荐选择，不代表任意其他组合也兼容，也不会替代启动器对依赖、互斥和顺序的检查。

字段规则见 [`schemas/collection.schema.json`](../schemas/collection.schema.json)，完整说明见[架构文档](../docs/ARCHITECTURE.md)。

修改后在仓库根目录执行：

```powershell
python -m pip install -r requirements-dev.txt
python scripts/validate_catalog.py
python scripts/build_catalog.py
python scripts/build_catalog.py --check
python -m unittest discover -s tests -v
```

不要直接编辑 `catalog/index.json`。
