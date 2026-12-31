# Mod 目录

这里维护真实的 Mod 元数据，**不存放安装包**。

English: [README.en.md](README.en.md)

每个 Mod 使用一个独立目录：

```text
mods/<category>/<mod-id>/mod.json
```

- 目录名必须与清单里的 `category`、`id` 完全一致。
- 八个分类目录已用 `.gitkeep` 占位；首个 Mod 入库后可以删除对应占位文件。
- 可从 [`templates/fbmod-mod.json`](../templates/fbmod-mod.json) 或 [`templates/tonga-plugin-mod.json`](../templates/tonga-plugin-mod.json) 开始。
- `mod.json` 必须同时提供简体中文和英文名称、简介；测试与兼容范围要写明实际验证到的内容。
- 有依赖、互斥或顺序关系时，在对应 `artifacts[]` 中填写关系字段；没有关系时可以省略，生成索引会补为空数组并将 `defaultOrder` 设为 `100`。
- 关系目标是 `{ "mod", "artifact", "version" }` 三元组，目标必须存在，并与来源使用相同的 `target` 和安装策略。`version` 使用架构文档 4.4 的统一 SemVer 约束语法。
- `requires` 的当前目录版本必须满足约束；`incompatible` 必须给出中英文原因和 `resolution`。互斥、顺序和资源重叠不是同一个概念。
- `artifacts[].sha256` 和 `artifacts[].size` 必须对应最终发布文件，不能填写占位值。
- `artifacts[].releaseTag` 记录安装包所在的 Release 标签（例如 `uv-v3`）；GitHub/CNB Release 下载地址必须填写与 URL 中标签一致的值。同一 Release 的多个 Mod 使用相同标签；该字段不改变安装包地址或校验值；迁移安装包到另一 Release 时，同步更新 `url` 和 `releaseTag`。
- `attachments[]` 用于登记作者原始说明、源码包、AI 提示词、模型署名或校验清单等**非安装资料**；每项填写稳定 `id`、`role`、中英文 `title`、`fileName`、HTTPS `url`、真实 `size` 和 `sha256`，可选 `description`、`language`、`contentType`。附件不参与安装、依赖、互斥、顺序或 Collection，也不得填写 `install`/`target`；文件上传到 HTTPS 地址，不提交到本目录。迁移附件地址时保持内容、大小和摘要不变，不要求提升 Mod 版本。
- 第三方 Mod 必须标明作者、来源和许可证；仓库的 GPLv3 不会自动覆盖它。
- 安装包放在 GitHub Release、对象存储或其他 HTTPS 地址，不提交到 `main`。下载地址可以迁移更新，无需因此提升版本号；只改地址时必须保持包内容、大小和 SHA-256 不变，更新 `url`、必要的 `releaseTag` 与 `updatedAt` 后重新生成索引，并保留旧归档。

分类定义在 [`catalog/categories.json`](../catalog/categories.json)，字段规则见 [`schemas/mod.schema.json`](../schemas/mod.schema.json)，关系与版本约束的完整语义见[架构文档](../docs/ARCHITECTURE.md#44-安装物关系与顺序)。

完整的打包、填写和 PR 流程见 [模组作者提交指南](../docs/模组作者提交指南.md)。发布前在仓库根目录执行：

```powershell
python -m pip install -r requirements-dev.txt
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json --package dist/my-mod-1.0.0.fbmod --update-package-metadata
python scripts/build_catalog.py
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json --package dist/my-mod-1.0.0.fbmod
```

`--package` 可以省略安装物 id（按文件名自动匹配），也可以显式写成 `ARTIFACT_ID=PATH` 或重复传入多个包。`--update-package-metadata` 只回填大小和摘要；脚本不会联网或执行安装包。

不要直接编辑 `catalog/index.json`。完整约束、安装包格式和启动器接入方式见[架构说明](../docs/ARCHITECTURE.md)。
