# AGENTS.md

本文件约束在本仓库工作的自动化代理、协作者和维护者。开始改动前，先读 [架构说明](docs/ARCHITECTURE.md) 和相关的 Schema；涉及英文用户可见内容时，同时更新对应的英文文档。

## 仓库目的

这是 Tonga-Pilot 启动器的 **Mod 目录与分发规范**，不是启动器源码仓库，也不是 Mod 安装器或游戏运行时。目标是用一份可校验的静态索引，让启动器按分类展示、下载、校验并安全安装《战地 5》TONGA 生态中的 Mod。

不要在本仓库实现启动器界面、注入、Frosty 应用逻辑或游戏目录修改代码。发现启动器侧需要配合时，更新协议与文档，不要假设另一仓库已经实现了这些能力。

## 不可违反的不变量

1. `catalog/index.json` 是生成产物，禁止手工编辑；修改源后运行 `python scripts/build_catalog.py`。
2. `catalog/categories.json` 是分类源；`mods/<category>/<id>/mod.json` 是 Mod 元数据源；`collections/<id>/collection.json` 是推荐组合源。
3. 一个 Mod 只有一个主分类；跨领域信息用标签，安装技术类型用 `artifacts[].kind` 和 `install` 表达。
4. Mod 的目录 `category`、`id` 和 Collection 的目录 `id` 必须与清单中对应字段完全一致；`id` 是稳定身份，改分类时同步移动目录并保留原 `id`。
5. 安装包不提交到 `main`。只记录 HTTPS 下载地址、真实字节数和 SHA-256，不记录本地路径。
6. 一个已发布版本的字节内容、大小和 SHA-256 不可变；下载地址可以因迁移 Release 或更换托管方而更新，无需因此提升 Mod ID 或版本号。修正包内容时发布新版本，不覆盖旧文件。
7. 不删除旧版本文件或修改已发布摘要来“修好”索引；回退能力优先于目录干净。
8. `main` 是默认目录入口，tag 是快照，Release 是文件存储。不要引入需要人工同步的长期 `release` 分支。
9. CNB 工作流镜像 Git 分支、标签，以及 GitHub 上已发布的 Release 和附件。以 GitHub 为唯一上游：草稿 Release 不同步；CNB 上的 Release 修改会被下一次同步覆盖，GitHub 删除 Release 或退回草稿时 CNB 对应 Release 会被删除。同步后的下载地址为 `https://cnb.cool/OldCat-CN/Tonga-Pilot-Mod/-/releases/download/<tag>/<fileName>`；只有同步成功后才能声称该地址可用。
10. 分类、Mod 和 Collection 的名称、简介均提供 `zh-CN` 与 `en`；缺少英文内容不是可接受的“稍后补”。
11. 校验通过只表示数据和引用自洽，不代表游戏内验证、安全审计或官方认可。不要扩大声明范围。

## 目录与职责

| 路径 | 职责 |
| --- | --- |
| `catalog/categories.json` | 分类 id、顺序、中英文名称和说明 |
| `catalog/icons/<mod-id>.png` | 可选的方形 PNG 缩略图；与 `mod.json` 的 `icon` 路径、大小和 SHA-256 对应 |
| `catalog/index.json` | 生成产物，启动器唯一读取入口 |
| `mods/<category>/<id>/mod.json` | 每个 Mod 的维护清单 |
| `collections/<id>/collection.json` | 每个推荐组合的维护清单 |
| `schemas/mod.schema.json` | Mod 清单 JSON Schema |
| `schemas/collection.schema.json` | Collection 清单 JSON Schema |
| `schemas/catalog.schema.json` | 生成索引 JSON Schema |
| `schemas/categories.schema.json` | 分类源 JSON Schema |
| `scripts/catalog_lib.py` | 共用校验、构建、摘要逻辑 |
| `scripts/validate_catalog.py` | 校验所有源文件 |
| `scripts/build_catalog.py` | 生成索引；`--check` 检查是否过期 |
| `scripts/check_mod_submission.py` | 作者提交前检查单个 Mod、匹配安装包并可按需回填大小和摘要 |
| `scripts/sync_releases_to_cnb.py` | 把已发布的 GitHub Release 和附件同步到 CNB |
| `templates/` | 可复制的 Mod、服务端插件与 Collection 清单模板 |
| `tests/` | 离线单元测试 |
| `docs/ARCHITECTURE.md` | 中文架构与协议 |
| `docs/ARCHITECTURE.en.md` | 英文架构与协议 |
| `docs/模组作者提交指南.md` | 中文模组作者提交指南 |
| `docs/MOD_AUTHOR_GUIDE.en.md` | 英文模组作者提交指南 |
| `assets/branding/` | README 图标 |
| `.github/workflows/validate-catalog.yml` | PR/推送校验 |
| `.github/workflows/sync-to-cnb.yml` | GitHub → CNB 引用、Release 与附件镜像 |

`mod.schema.json`、`collection.schema.json` 与 `catalog.schema.json` 各自保留所需完整定义，不跨文件引用。修改字段时必须同步三份 Schema、模板和测试；生成器会去掉清单里的编辑器专用 `$schema` 字段。

## 修改前先运行

需要 Python 3.10+。依赖只有 `requirements-dev.txt` 中的 `jsonschema`。

```powershell
python -m pip install -r requirements-dev.txt
python scripts/validate_catalog.py
python scripts/build_catalog.py --check
python -m unittest discover -s tests -v
```

仓库当前收录 15 个客户端 Mod（3 个 UV V3 条目，以及“勒热夫 V1”“炮击信号枪 V1”和 BFV 3635338 合集的 8 个条目），尚无 Collection；空目录仍是合法状态。不要为了消除空目录而制造示例 Mod、伪造下载地址或提交样本包。

## 添加或更新 Mod

1. 先读架构文档和 `schemas/mod.schema.json`。
2. 从 `templates/fbmod-mod.json` 或 `templates/tonga-plugin-mod.json` 复制，不要直接在模板原文上发布。
3. 放到 `mods/<category>/<id>/mod.json`；`category` 必须与目录分类一致，`id` 必须与目录名一致。
4. 从实际发布文件取得 `size` 与 `sha256`。拒绝占位摘要、占位域名、虚构大小和未上传的地址。
5. 填写真实作者、来源、许可证、兼容数据版本、Frosty 版本、成熟度和测试范围。只写真正验证过的内容；未覆盖的组合写入说明，不写成保证。
6. 有依赖、互斥或顺序关系时，在对应 `artifacts[]` 中声明 `requires`、`recommends`、`incompatible`、`loadAfter`、`loadBefore` 和需要覆盖的 `defaultOrder`。关系只能引用当前目录中存在的目标安装物，来源与目标必须使用相同 `target` 和 `install.strategy`；无关系时可以省略，生成索引会补为空数组和 `defaultOrder: 100`。
7. 运行校验、重建索引和测试，提交清单与索引的同一组变更。

仅迁移下载地址且包内容不变时，可以保留 Mod ID、版本号、大小和 SHA-256，更新 `url`、必要的 `releaseTag` 与 `updatedAt`，保留旧归档后重新生成索引；无需发布新版本。包内容变化时才需要新版本和新摘要。

模板中的 `example.com`、零摘要和示例文本仅用于展示结构。校验会拒绝保留这些值的正式清单。

## 添加或更新 Collection

1. 先读架构文档 4.5 节和 `schemas/collection.schema.json`，从 `templates/collection.json` 复制到 `collections/<id>/collection.json`。
2. 目录名与 `id` 一致；`target` 只能是 `client` 或 `server`，成员安装物必须与之匹配。
3. `members` 写出具体 Mod、安装物和版本约束。所有成员必需依赖也必须列入，不得包含当前版本生效的硬互斥。
4. 如需固定顺序，`order` 必须恰好包含每个成员一次，并满足成员的 `loadAfter` 与 `loadBefore`。
5. `compatibility` 只填写实际测试过的环境；客户端组合必须填写实测 Frosty 版本。
6. 运行校验、重建索引和测试。Collection 是经过整理的推荐选择，不是全兼容声明，也不替代启动器校验。

## 分类与字段规则

稳定分类 slug：

- `weapons`：武器与步兵
- `vehicles`：载具
- `maps-modes`：地图与模式
- `characters-cosmetics`：角色与外观
- `gameplay`：玩法与人机
- `visual-audio`：画面与音效
- `ui-qol`：界面与体验
- `server-tools`：服务端与工具

`other` 只作为启动器遇到未知未来分类时的展示保底，不写入正常 Mod。新增或重命名分类时，先改 `catalog/categories.json`，再检查 Schema 中的 `category` 枚举、文档和测试；不要只改界面名称。

字段约定：

- `id`：小写字母、数字、连字符，创建后不复用；
- `version`：SemVer；
- `channel`：`stable` 或 `beta`；
- `maturity`：`experimental`、`tested` 或 `stable`；
- 关系目标和 `compatibility.pilot` 使用统一 SemVer 约束：`*`、精确版本，或空格分隔且全部满足的比较器（如 `>=1.0.0 <2.0.0`）；不支持 `||`、`^`、`~`、部分版本通配和连字符范围；
- 手写清单可以省略五个关系数组和 `defaultOrder`；生成索引始终包含它们，省略时分别补为 `[]` 和 `100`；
- `requires` 缺失或当前版本不满足时阻止；`recommends` 不自动安装；`incompatible` 为对称且不传递的硬互斥，必须有中英文 `reason` 和 `resolution`；
- `loadAfter`/`loadBefore` 只在两者同时启用且目标版本在范围内时生效，不隐含安装；`defaultOrder` 只是同作用域提示，并列按 Mod id、artifact id 稳定排序；
- 资源重叠不是硬互斥，默认顺序不能解决硬互斥；`target: none` 的手动安装物关系仅供展示；
- `license`、`source`：不能缺省，不能指向占位域名；
- `icon`（可选）：`path` 相对 `catalog/`（例如 `icons/<id>.png`），`sha256`/`size` 必须与实际文件一致；文件必须是正方形、最大 128×128 像素、不超过 256 KiB 的 PNG 缩略图，不提交原始 256×256 图标或把图片嵌入索引。只有对应 `.fbmod` 包内实际包含可读取的 Mod 图标资源时才生成并填写 `icon`；包内没有图标（`Icon` 条目为空或没有内嵌图标载荷）时必须省略 `icon` 且不创建缩略图，不得借用外部图片、同一 Release 其他包的图标或自行生成占位图/文字图。缩略图的来源映射记录在 `catalog/icons/SOURCE.md`。
- `attachments`（可选）：仅用于展示和直接下载的非安装资料列表，例如作者原始使用说明、源码包、AI 提示词、模型署名或校验清单。每项必须有 `id`、`role`（`guide`、`source`、`prompt`、`attribution`、`checksum` 或 `other`）、中英文 `title`、`fileName`、HTTPS `url`、精确 `size`、`sha256`，可选 `description`、`language`、`contentType`。附件不参与安装、依赖、互斥、顺序、启用状态或 Collection；不得给附件填写 `install`/`target`，也不得把它们伪装成 `manual-archive` 来获取安装语义。

## 安装物与包格式

`attachments` 中的源码、说明和提示词是资料，不是安装物。它们只允许放在 Release 等 HTTPS 地址中，不提交进 Git，也不得放进 `mods/<category>/<id>/` 目录。附件地址可以迁移更新；只改地址时，保持文件内容、大小和 SHA-256 不变。

允许的组合是固定的，不能交叉：

| kind | target | strategy |
| --- | --- | --- |
| `fbmod` | `client` | `frosty-pack` |
| `tonga-plugin` | `server` | `tonga-plugin` |
| `external-tool` | `none` | `manual` |
| `manual-archive` | `none` | `manual` |

服务端插件 ZIP：

- 只能有一个顶层目录；
- 顶层目录名等于 `install.pluginDirectory`；
- 不含绝对路径、`..`、符号链接或设备文件；
- 不要求覆盖玩家运行数据或作者本机配置。

`registerInModList: true` 表示启动器维护 `plugins\modlist.txt`，按明确的 `loadAfter`/`loadBefore` 约束和 `defaultOrder` 提示插入；维护时必须保留用户已有条目。

Frosty 的 `.fbmod` 需要创建/更新 Pack、编译并应用，缓存文件不算生效。不要在本仓库声称“复制 `.fbmod` 就能加载”，不要编写未经验证的 Frosty 自动化步骤。

## 启动器协议

如果修改目录协议，保持以下语义：

- 启动器只获取静态 `catalog/index.json`；不 clone、不枚举目录、不依赖 GitHub API 配额；
- 使用 `ETag` / `If-None-Match` 缓存，完整解析并校验后才整体替换；
- 来源或备用镜像失败时保留有效缓存，不混合不同快照；
- `icon.path` 相对当前生效的索引 URL 解析，缩略图只在卡片可见时按需加载并按 SHA-256 缓存，缺失或失败时回退分类占位，不据此下载安装包；
- `attachments` 只在 Mod 详情的独立附件/文档区展示；启动器按选定索引快照中的 URL、`size` 和 `sha256` 下载，不自动打开、执行或解压，不把附件计入“已下载/已安装/已启用/已应用”的安装物状态，也不让附件参与依赖、互斥、顺序或 Collection；
- 下载按选定索引快照中的 URL、大小、SHA-256 执行，不在中途重读 `main`；后续快照可以更新下载地址，但同一版本的包内容和摘要不变；
- “已下载、已安装、已启用、已应用”是不同状态；
- 修改游戏前确认游戏退出，先暂存再提交，失败回滚；
- 当前仓库不包含启动器实现，不要在文档里把建议模块描述成已经存在的类或功能。

启动器模块和流程建议见架构文档第 6、7 节。

## 校验与 CI

- `.github/workflows/validate-catalog.yml` 在 `mods`、`collections`、`schemas` 等相关路径变化时运行源校验、索引过期检查和单元测试。
- `.github/workflows/sync-to-cnb.yml` 在推送分支/标签、Release 事件、每小时定时和手动触发时执行；先镜像所有分支与标签，再在 Release 事件、定时或手动触发时同步已发布的 Release 和附件。GitHub Release 附件的新增/替换/删除不会单独触发 `release` 事件，因此依赖定时全量对齐或手动触发。
- CNB Release 同步以 GitHub 为准：创建时先建 CNB 草稿，附件对齐后再发布；附件使用永久保留（`ttl=0`）；未变化的附件不重复上传；GitHub 删除或退回草稿的 Release 会从 CNB 删除。同步需要 `CNB_TOKEN` 具备现有 Git 写入权限和 `repo-release:rw`。
- 校验与镜像由推送独立触发，镜像不会等待校验结果；需要强制合并门禁时，在 GitHub 仓库设置中把 `validate` 设为必需检查。
- 不要绕过校验直接提交过期索引。`build_catalog.py --check` 要求字节级一致。
- 若改变校验规则，先补单元测试；不要为了通过测试放宽安全约束。
- 默认校验不访问网络。新增联网校验必须是显式步骤，限制目标为 HTTPS，不能执行下载内容。
- `check_mod_submission.py` 是作者本地预检，复用仓库校验，不上传或提交安装包；`--update-package-metadata` 只回填实测大小和 SHA-256。修改其行为时同步更新 `tests/test_check_mod_submission.py` 和中英文作者指南。

## 文档与本地化

- `README.md` 与 `README.en.md` 结构保持对应；新增用户可见章节时两边都更新。
- 架构变更同步更新 `docs/ARCHITECTURE.md` 与 `docs/ARCHITECTURE.en.md`。
- 字段、模板或发布流程变化时更新 `mods/README.md`、`mods/README.en.md`、`collections/README.md`、`collections/README.en.md` 和相关命令。
- README 风格参考 Tonga-Pilot：居中标题、徽章、中英文切换、清晰的状态提示和边界声明。不要复制不属于本项目的截图、下载量或已验证声明。
- 文档中已有文件使用相对链接；跨仓库链接使用真实 HTTPS 地址。
- 保持“当前状态”准确：未实现的启动器功能标为计划，不写成已可用。

## 安全、权利与边界

- 不在仓库中提交令牌、Cookie、账号、个人路径、内网地址或私钥。
- 不自动执行或打开下载的脚本、可执行文件、源码、AI 提示词或文档；`external-tool`、`manual-archive` 和 `attachments` 都只能由用户主动下载并阅读/处理。
- SHA-256 只用于完整性校验，不是发布者身份证明。不要把它描述成安全签名。
- 不随意修改 `LICENSE`，也不要把本仓库 GPLv3 扩展为对第三方 Mod 的授权；`catalog/icons/` 缩略图仅来自对应包内实际内嵌的 Mod 图标，仍受对应 Mod 作者许可约束。包内没有图标的 Mod 由启动器使用分类占位，不在目录中放替代图片。
- 收录第三方 Mod 必须有作者、来源、许可证或再分发依据；不确定时先不收录，不用临时占位代替。
- 所有内容仅面向 TONGA 服务器与已获授权的局域网私有服务器；不得加入官方服务器使用指导、反作弊绕过或访问控制绕过。
- 不编造测试结果、兼容版本、下载数量或社区认可。未知就写明未知。

## 完成标准

一次仓库改动在以下条件全部满足时才算完成：

- Mod、Collection 源清单和分类符合 Schema；
- `attachments` 的 ID、文件名、URL、大小和摘要通过校验，且未混入安装物字段；
- 所有 `icon` 引用的缩略图文件存在，大小、SHA-256 和方形 PNG 尺寸通过校验；
- `catalog/index.json` 已通过脚本重新生成；
- `validate_catalog.py`、`build_catalog.py --check` 和全部单元测试通过；
- 中英文文档与受影响的中英文 README 已同步；
- 没有提交安装包、运行数据、密钥或占位发布信息；
- 对未验证或仅为计划的启动器能力保持明确标注。
