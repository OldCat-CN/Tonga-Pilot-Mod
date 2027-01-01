# 架构说明

本文说明 Tonga-Pilot Mod 仓库的数据约定、发布方式，以及 [Tonga-Pilot](https://github.com/OldCat-CN/Tonga-Pilot) 启动器应如何读取和安装其中的 Mod。本文描述的是**本仓库和启动器之间的协议**；启动器界面与安装器代码不在本仓库。

## 1. 定位与边界

本仓库是面向《战地 5》TONGA 私人服务器与已授权局域网环境的 **Mod 目录及分发规范**，不是游戏运行时、不是 Frosty 的替代品，也不直接修改游戏文件。

职责分为两侧：

| 仓库负责 | 启动器负责 |
| --- | --- |
| 分类、Mod 元数据、兼容性声明 | 按分类展示、搜索和筛选 |
| 安装物类型、地址、大小与 SHA-256 | 下载、校验、缓存、安装与回滚 |
| 依赖、互斥、兼容性和加载顺序声明 | 解析依赖、生成安装计划并执行 |
| Schema、生成器和 CI 校验 | 展示验证状态、处理失败并向用户说明 |
| 记录来源与许可证信息 | 在应用前确认授权与使用边界 |

目录协议当前为 `schemaVersion: 1`，已包含安装物级关系、版本约束和 collection 规范；仓库已收录 15 个客户端 Mod（3 个 UV V3 条目，以及“勒热夫 V1”“炮击信号枪 V1”和 BFV 3635338 合集的 8 个条目），尚无 collection，启动器的 Mod 页面仍待接入。只有元数据通过校验，不代表安装包已通过游戏内验证。

## 2. 分发入口：main、tag 与 Release

### 2.1 默认读取 main

`main` 是默认的目录入口，维护策略上只接受通过校验的合并；需要在 GitHub 仓库设置中把 `validate` 设为必需检查。启动器读取 `main` 上的 `catalog/index.json`，**不克隆仓库，也不遍历目录**。

原因：

- 目录合并后即可被发现，不需要再次手动创建 Release；
- 现有 [CNB 镜像工作流](../.github/workflows/sync-to-cnb.yml) 会复制分支和标签，因此目录索引可以随 Git 提交镜像；
- 启动器不需要调用 GitHub Contents/Releases API 枚举文件，也不依赖 API 配额。

### 2.2 索引可变，安装包内容不可变

`catalog/index.json` 本身可以随着 `main` 前进；它引用的安装包版本必须保持内容固定：

- 同一版本的字节内容、大小和 SHA-256 不可变；
- 下载地址是获取位置，可以因迁移 Release 或更换托管方而更新；更新地址不要求提升 Mod ID 或版本号；
- 更新地址时必须保持包内容不变，并同步更新清单中的 `url`；Release 下载地址还必须更新 `releaseTag` 并使其与新 URL 一致；
- 旧版本归档保留一段合理时间，以兼容旧索引缓存并支持回退；
- 需要修订同一个版本的包内容时，发布一个新的 Mod 版本和新摘要，不覆盖旧文件。

不要假设两次请求之间 `main` 没有变化。启动器应缓存一份完整索引，只使用这份索引解析当前操作；下载时直接使用该选定快照中的地址、大小和校验值，不要在下载过程中重新读取 `main` 头指针。后续快照可以更新清单中的下载地址，但不得改变该版本记录的包内容和摘要。

### 2.3 Release 只承载文件，并同步到 CNB

GitHub Release 适合保存 `.fbmod`、插件 ZIP 等较大附件，也能作为版本归档，但不承担目录发现职责。tag 用于标记可复现的目录快照。

[CNB 镜像工作流](../.github/workflows/sync-to-cnb.yml)除分支和标签外，还会把 GitHub 上已发布（包括预发布）的 Release 标题、说明、状态和附件同步到同名 CNB 仓库。草稿 GitHub Release 不同步。需要国内镜像时，清单可以使用以下 CNB Release 地址格式：

```text
https://cnb.cool/OldCat-CN/Tonga-Pilot-Mod/-/releases/download/<tag>/<fileName>
```

同步以 GitHub 为唯一上游：在 CNB 手动修改 Release 或附件会在下一次同步时被覆盖或删除；GitHub 删除 Release 或将其退回草稿时，CNB 对应 Release 会被删除。删除 Release 不会单独删除 Git 标签，标签仍由分支和标签镜像维护。同步先创建 CNB 草稿，附件对齐后再发布；附件使用永久保留（`ttl=0`），未变化的附件不重复上传。GitHub Release 附件的新增、替换和删除不会单独触发 `release` 事件，因此工作流在 Release 事件之外还会每小时全量对齐，并支持手动触发。仓库的 `CNB_TOKEN` 需要 Git 写入权限和 `repo-release:rw`。

只有实际同步成功后，才能把 CNB 地址视为可用；清单仍以选定索引快照中的地址、大小和 SHA-256 为准，不假设两次请求之间镜像已经完成。

目录地址可以通过启动器的仓库设置替换。主地址失败时可以先使用一份仍然有效的本地缓存，再尝试备用地址；不能把不同索引中的分类、Mod 和下载地址拼成一份目录。

镜像的静态索引地址为：

```text
https://cnb.cool/OldCat-CN/Tonga-Pilot-Mod/-/git/raw/main/catalog/index.json
```

启动器应对主源和镜像分别维护 `ETag` 与缓存来源；备用源必须返回一份完整、通过校验的索引。目录展示层应动态读取 `categories` 及中英文名称，并在本地保留一份轻量的分类字段，进入页面时先显示本地分类，刷新成功后再增量更新；新增分类、未知渠道、未知成熟度或未知安装类型不应导致整份目录被拒绝。只有明确识别且目标侧匹配的安装组合才允许进入自动下载或安装流程，未知组合只提供来源和说明。未知的主版本 `schemaVersion` 仍然拒绝并提示更新启动器。

### 2.4 稳定与测试通道

每个 Mod 用 `channel: "stable" | "beta"` 声明分发通道，用 `maturity` 声明实际验证程度。这两个字段相互独立，不能由其中一个推导出另一个：`channel: "stable"` 只表示通过稳定通道分发，`maturity: "stable"` 只表示成熟度评价；把任一字段设为 `stable` 都不会自动修改另一个字段。启动器可以选择是否显示 beta 内容，但不应因为 Mod 出现在 `main` 就把它标成“已验证”。

整个仓库初期只使用 `main`。需要试用分支时，可以另建 `beta` 索引或分支；不建议长期维护一个需要手工双向同步的 `release` 分支。需要整库快照时使用 tag。

## 3. 仓库结构与产物

```text
.
├─ catalog/
│  ├─ categories.json        # 手工维护的分类源
│  ├─ icons/                 # 可选的方形 PNG 缩略图
│  └─ index.json             # 生成产物，启动器唯一入口
├─ mods/
│  ├─ README.md
│  └─ <category>/<mod-id>/mod.json
├─ collections/
│  ├─ README.md
│  └─ <collection-id>/collection.json
├─ schemas/
│  ├─ categories.schema.json
│  ├─ mod.schema.json
│  ├─ collection.schema.json
│  └─ catalog.schema.json
├─ scripts/
│  ├─ catalog_lib.py
│  ├─ validate_catalog.py
│  ├─ build_catalog.py
│  ├─ check_mod_submission.py
│  └─ sync_releases_to_cnb.py
├─ templates/
├─ tests/
├─ docs/
└─ .github/workflows/
```

| 文件 | 性质 | 由谁修改 |
| --- | --- | --- |
| `catalog/categories.json` | 分类源 | 维护者 |
| `mods/<category>/<id>/mod.json` | Mod 元数据源 | 提交者 |
| `catalog/icons/<mod-id>.png` | 可选的方形缩略图（≤128×128 PNG） | 提交者/维护者 |
| `collections/<id>/collection.json` | 推荐组合元数据源 | 提交者 |
| `catalog/index.json` | 完整索引 | 只由 `build_catalog.py` 生成 |
| `schemas/*.json` | 机器可读契约 | 维护者 |
| `assets/` | 图标等小文件 | 维护者 |

分类文件夹用于维护和审阅，启动器不根据文件夹猜测分类；分类、顺序和中文/英文名称全部来自索引。

安装包不提交进 `main`。Git 可以很好地镜像文本和清单，但不适合长期累积大二进制；Release 附件由专门的 Release 同步任务镜像，不进入 Git 历史。

### 3.1 索引结构

索引包含：

- `schemaVersion`：当前为 `1`；
- `revision`：内容摘要，不是时间戳；
- `categories`：分类及其显示名称、说明、顺序；
- `mods`：完整的 Mod 元数据，启动器无需再逐个请求 `mod.json`；每个 Mod 可带可选的 `icon` 对象（`path`、`sha256`、`size`），`path` 相对 `catalog/`，例如 `icons/uv-vehicles.png`；也可带可选的 `attachments` 展示资料列表；
- `collections`：完整的推荐组合元数据。

`revision` 的计算方式是：取不含 `revision` 的索引对象（`schemaVersion`、`categories`、`mods`、`collections`），以键排序、无多余空格、UTF-8 编码的 JSON 计算 SHA-256。启动器可用它判断缓存是否变化；它只证明内容一致，不是发布者签名。

## 4. 数据模型

Mod 字段的完整约束在 [`schemas/mod.schema.json`](../schemas/mod.schema.json)，组合字段在 [`schemas/collection.schema.json`](../schemas/collection.schema.json)。编辑器可以把清单的 `$schema` 指向对应文件；`$schema` 只是编辑提示，不会进入索引。

### 4.1 身份与展示

- `id`：小写英文、数字和连字符组成，创建后不复用；
- `version`：SemVer，例如 `1.2.0` 或 `1.3.0-beta.1`；
- `name`、`summary`、`description`：均必须同时有 `zh-CN` 与 `en`；
- `category`：唯一主分类；
- `tags`：最多 12 个稳定 slug，用于表达多个侧面；
- `authors`、`license`、`source`、`homepage`：来源和权利信息；
- `icon`（可选）：`path`、`sha256`、`size`；是 Mod 图标的方形 PNG 缩略图（推荐 96×96，最大 128×128、256 KiB），不是安装包内的原图。`path` 相对 `catalog/`（即 `index.json` 所在 URL），启动器从当前索引来源解析它。
- `attachments`（可选）：非安装资料列表，不参与安装或依赖解析；字段与展示规则见 4.6。

主分类回答“它主要是什么”，标签回答“它还涉及什么”。一个人机 Mod 的主分类可以是 `gameplay`，同时带 `server`、`ai` 标签，而安装类型仍是服务端插件。

### 4.2 安装物

一个 Mod 至少有一个 `artifacts` 条目。type 与安装策略绑定，不能把 `.fbmod` 标成服务端插件，也不能用清单诱导启动器直接执行任意文件：

| `kind` | `target` | `install.strategy` | 含义 |
| --- | --- | --- | --- |
| `fbmod` | `client` | `frosty-pack` | 客户端资源包，交给 Frosty 适配层 |
| `tonga-plugin` | `server` | `tonga-plugin` | 服务端插件 ZIP，按目录解压并登记 |
| `external-tool` | `none` | `manual` | 外部工具，只展示步骤，不自动安装 |
| `manual-archive` | `none` | `manual` | 无法可靠自动安装的压缩包 |

在生成索引中，每个安装物必须包含以下字段：

- `id`：在所属 Mod 内唯一；
- `fileName`：仅文件名，不含路径，拒绝 Windows 保留名和非法字符；
- `url`：HTTPS 绝对地址，不使用内嵌用户名或密码；
- `releaseTag`（可选）：安装包所在 GitHub/CNB Release 的标签；URL 是 Release 下载地址时必须填写且与 URL 中的标签一致。多个 Mod 可以共享同一个标签，表示它们来自同一 Release；该字段只用于识别、分组和排序，不参与安装或依赖解析；
- `size`：精确字节数；
- `sha256`：小写十六进制摘要，不能是占位值；
- `install`：与 kind 对应的策略；
- `requires`、`recommends`、`incompatible`、`loadAfter`、`loadBefore` 和 `defaultOrder`：安装物级关系与顺序声明。

手写清单只要求填写 `id`、`kind`、`target`、`fileName`、`url`、`size`、`sha256` 和 `install`。五个关系数组与 `defaultOrder` 可以省略；生成索引时分别补为 `[]` 和 `100`，因此启动器读取到的索引结构不变。

`releaseTag` 不是启动器下载或安装的门禁，也不保证内容已经经过游戏内验证。没有该字段的旧索引仍可读取；启动器可以按标签分组，并结合 Mod 的 `publishedAt`（缺失时退回 `updatedAt`）安排“按发布包”排序；同组内优先遵循 `loadAfter`/`loadBefore` 的先后约束，再按 `defaultOrder` 升序，最后才使用标题等稳定次序。Release 标签只说明归档位置，不替代版本号和 SHA-256 校验。

一个 Mod 可以同时有一个客户端资源包和一个服务端插件。启动器要分别解析每个安装物，分别判断目标机器、依赖和失败回滚，不能把整个 Mod 简化成单一“启用”开关。

### 4.3 兼容性与成熟度

- `compatibility.bfvDataHeads`：实测过的 BFV 数据版本；
- `compatibility.frostyVersions`：实测过的 Frosty 版本；
- `compatibility.pilot`：启动器版本约束声明，使用 4.4 的同一语法；
- `compatibility.notes`：范围之外的已知风险；
- `channel`：分发通道，`stable` 为稳定通道，`beta` 为试用通道；
- `maturity`：实际验证程度，`experimental` 为实验性，`tested` 为已测试，`stable` 为稳定；
- `updatedAt`、`publishedAt`：RFC 3339 时间，必须带时区。

这些字段是作者声明和维护者审阅的记录，不是自动检测结果。启动器应先按本机实际版本过滤并展示风险，不能把“文件能解压”当成“游戏内有效”。

安装物可以声明自己的 `compatibility`。启动器按字段覆盖 Mod 级对应字段：安装物有该字段时使用安装物声明，没有时才回退到 Mod 级；数组是整项替换，不做追加。安装物级声明用于客户端与服务端实测范围不同的情况。

### 4.4 安装物关系与顺序

依赖、互斥和顺序关系都挂在具体安装物上。目标用 `mod`、`artifact`、`version` 三元组引用；`version` 必须是统一的 SemVer 约束：

- `*` 表示任意版本；
- 或一个精确版本（可写 `=1.2.3`）；
- 或多个空格分隔、必须全部满足的比较器，例如 `>=1.0.0 <2.0.0`；
- 不支持 `||`、`^`、`~`、部分版本通配或连字符范围；预发布版本按 SemVer 优先级参与比较。

生成索引中的每个安装物都有以下字段。手写清单只在需要时声明；省略的五个关系数组在索引中补为 `[]`，省略的 `defaultOrder` 补为 `100`：

- `requires`：必须存在、且当前目录版本满足约束的目标安装物；缺失或不满足时阻止启用；
- `recommends`：可选建议，不默认安装，不阻止启用；
- `incompatible`：硬互斥；每条包含中英文 `reason` 和 `resolution`，取值为 `choose-one`、`compatibility-patch` 或 `unknown`；
- `loadAfter`、`loadBefore`：目标在当前版本范围内时，两者同时启用必须满足的先后约束，不隐含安装对方；
- `defaultOrder`：同作用域内的默认顺序提示，数字越小越靠前；并列时按 Mod id、artifact id 的稳定次序决定。

目标必须存在，且必须与来源使用相同的 `target` 和 `install.strategy`。校验脚本还会拒绝自引用、重复目标、无效的版本约束，以及 `requires` 当前版本不满足的情况。依赖环始终拒绝；顺序约束按同作用域计算，当前版本采用的保守规则是只要存在顺序环就拒绝，不借助硬互斥关系推断其无害。启动器仍要在实际启用的安装物集合上重新检查。

必需依赖不能强制一组当前版本已声明硬互斥的安装物共存：即使互斥只由依赖目标声明，校验也会拒绝，因为互斥按对称关系处理。

互斥是对称且不传递的：A 声明与 B 互斥，选择 A 后也不能启用 B；A 与 B 互斥、B 与 C 互斥，不代表 A 与 C 互斥。只有目标当前版本匹配声明范围时，`recommends`、互斥或顺序关系才在该快照中生效；不匹配时保留声明但不参与本次组合。`requires` 则必须由当前目录版本满足。

默认顺序只是提示，不能覆盖明确的先后约束，也不能解决硬互斥。修改相同文件或资源只是重叠信号，不是硬互斥；后续能否由排序、合并或兼容补丁处理，需要相应加载器的实际证据。`target: none` 的手动安装物无法由启动器保证启用，其关系只作展示。

### 4.5 推荐组合（Collection）

collection 源文件位于 `collections/<id>/collection.json`，Schema 为 [`schemas/collection.schema.json`](../schemas/collection.schema.json)。完整索引在 `collections` 数组中提供所有有效组合。

每个 collection 必须包含唯一 `id`、中英文名称和简介、至少一名维护者、目标侧 `target`、至少一个 `members` 和一个 `compatibility`。`target` 只能是 `client` 或 `server`，每个成员必须引用具体 Mod、安装物和版本约束，且目标侧一致。`order` 可选；提供时必须恰好包含每个成员一次。组合的兼容范围必须写明实际测试过的数据版本和启动器版本，客户端组合还必须写明实测 Frosty 版本。

collection 是自包含的推荐选择：成员所需的依赖也必须列入 `members`；成员之间不能存在当前版本生效的硬互斥；若提供 `order`，其顺序必须满足成员的 `loadAfter` 与 `loadBefore`。所有成员版本约束都必须由当前目录满足。

collection 不代表“所有兼容组合”，也不替代启动器对依赖、互斥、顺序和本机环境的检查。当前目录只提供每个 Mod 的当前版本，collection 不提供历史版本锁定或自动降级。

### 4.6 展示附件（Attachments）

Mod 可以在顶层声明可选的 `attachments[]`，用于提供作者原始使用说明、源码包、AI 提示词、模型署名或校验清单等非安装资料。附件不是 `artifacts`，不参与安装、启用、应用、依赖、互斥、顺序或 Collection；不得填写 `install`/`target`，也不得把资料伪装成 `manual-archive` 或 `external-tool`。

每个附件包含：

- `id`：在所属 Mod 内唯一的稳定 slug；
- `role`：`guide`、`source`、`prompt`、`attribution`、`checksum` 或 `other`；
- `title`：中英文附件标题；
- `fileName`：仅文件名，不含路径，符合现有文件名安全规则；
- `url`：HTTPS 地址，不使用内嵌用户名或密码；后续快照可以更新该地址，但须保持同一版本的包内容和摘要；
- `size`：精确字节数；
- `sha256`：小写十六进制摘要，不能是占位值。

可选字段为 `description`（中英文说明）、`language`（语言标签，如 `zh-CN`）和 `contentType`（MIME 类型，如 `text/plain; charset=utf-8` 或 `application/zip`）。

同一 Mod 内附件的 `id` 与 `fileName` 必须各自唯一，且附件文件名不能复用该 Mod 安装物的文件名。不同 Mod 可以引用同一个 URL，例如同一 Release 的共享说明；每个引用仍须记录相同的真实大小与摘要。附件原件托管在 Release 等 HTTPS 地址，不提交到 Git。迁移附件地址时，保持文件内容和摘要不变并更新清单即可，不要求提升 Mod 版本。同一 Release 中需要多个同名文件时，发布时应使用不同的 `fileName`（可加前缀），但文件内容和摘要保持不变；已发布附件不得覆盖。

启动器应在 Mod 详情页使用独立于安装物的“附件/文档”区，显示标题、类型、文件名和大小，并支持逐个下载；下载沿用选定索引快照中的 URL、大小与 SHA-256 校验，保存到用户选择的下载位置。启动器不得自动打开、执行、解压或安装附件，也不得把附件下载视为安装物“已下载/已安装/已启用/已应用”。源码、提示词等资料应明确标为可选参考，启动器不得从附件内容推导依赖、互斥或安装规则，也不得把附件作为 Collection 成员。

## 5. 校验、生成与发布

本地需要 Python 3.10+：

```powershell
python -m pip install -r requirements-dev.txt
python scripts/validate_catalog.py
python scripts/build_catalog.py
python scripts/build_catalog.py --check
python -m unittest discover -s tests -v
```

`validate_catalog.py` 校验源文件；`build_catalog.py` 只有在源文件通过后才写入索引；`--check` 语义上要求已提交索引与重新生成的结果逐字节一致。CI 同时运行这三类检查以及单元测试。

`validate_catalog.py` 还会离线检查每个 `icon` 引用的 `catalog/icons/*.png`：文件存在、大小与 SHA-256 和清单一致，并且是正方形、不超过 128×128 像素的 PNG；整个校验不联网。

`validate_catalog.py` 同时校验 `attachments`：同一 Mod 内附件 ID 与文件名不得重复，文件名不得复用安装物或包含路径/Windows 非法名称，URL 必须是有效且非占位的 HTTPS 地址，摘要不得为零占位值，标题与可选说明的中英文文本不得为空。附件不做网络下载检查，也不执行其内容。

作者提交前可按[模组作者提交指南](模组作者提交指南.md)使用 `scripts/check_mod_submission.py`。脚本要求清单已位于 `mods/<category>/<id>/mod.json`，复用全仓库校验和索引过期检查；`--package` 可按 `fileName` 自动匹配安装物，也可写成 `ARTIFACT_ID=PATH`，并核对本地最终文件的字节数、SHA-256 和服务端插件 ZIP 的目录安全要求。`--update-package-metadata` 只回填实测大小与摘要，不重建索引。脚本默认不联网，也不执行或解包安装包内容。

发布流程：

1. 按分类在 `mods/<category>/<id>/mod.json` 新建或更新 Mod 清单，或在 `collections/<id>/collection.json` 新建或更新推荐组合；可复制 `templates/` 中的模板。
2. 上传安装包到 HTTPS 地址，取得真实大小和 SHA-256。作者原始说明、源码、提示词等资料如需展示，作为独立 HTTPS 附件上传，不提交到 Git。之后仅迁移下载地址时，保留原内容和摘要，更新清单中的 URL 及必要的 `releaseTag`，并重新生成索引。
3. 填写来源、许可证、兼容性、成熟度、可选 `attachments`，以及安装物级依赖、互斥、顺序或 collection 成员，只声明实际测试过的范围。
4. 运行校验、重建并检查索引。
5. 通过 Pull Request 合并。校验工作流由相关推送和 PR 触发，CNB 镜像由推送、Release 事件、定时和手动触发独立运行，镜像不会等待校验结果；合并前应确认校验通过，并在仓库设置中启用必需检查。

CI 默认不下载安装包；在添加远程文件检查任务时，仍需由发布流程在打包阶段核对文件大小和哈希。校验通过只能说明格式、引用和声明自洽，不等于安全审计或游戏内验收。

## 6. 启动器接入设计

以下模块建议放在 Tonga-Pilot 仓库，而不是这个目录仓库。名称是职责划分，不要求逐字对应现有代码。

### 6.1 建议分层

在 `TongaPilot.Core` 中：

- `ModCatalogDocument`：严格映射当前 `schemaVersion` 的只读模型；
- `ModCatalogClient`：条件请求、缓存、备用来源、校验 schema 与 revision；
- `ModPackageStore`：临时下载、流式哈希、精确大小检查、内容寻址缓存；
- `ModResolver`：版本约束、安装物关系、互斥、顺序、本机兼容性和配置档；
- `ModInstallPlan`：每个安装物的目标、策略、顺序和回滚点；
- `FrostyApplyAdapter`：应用客户端资源包的唯一出口；
- `TongaPluginInstaller`：服务端插件解压、登记和更新；
- `ModStateStore`：独立记录安装来源、版本、哈希、文件清单和启用状态。

在 `TongaPilot.Application` 中编排“检查更新、准备安装、应用、启动前预检、失败恢复”；在 `TongaPilot.App` 中只处理页面状态、命令和提示。现有 Bot 插件更新器可以保留为专门的适配器，但不应让通用 Mod 直接覆盖它的数据目录。

### 6.2 读取与缓存

1. 从主来源请求静态索引，发送 `If-None-Match`，有缓存可用时处理 `304`。
2. 收到 `200` 后先解析 JSON、校验 schema 和 `revision`，再整体替换本地缓存。
3. 主来源失败时先保留有效缓存，再尝试备用来源；备用索引同样必须完整有效。
4. 界面只使用已提交到本地的那一份索引；刷新失败不能清空当前列表。
5. 不对整个仓库执行 clone、pull 或按目录枚举，也不在启动时下载所有 Mod。
6. 缩略图只在对应卡片可见时按需加载：`icon.path` 相对当前生效的索引 URL 解析（GitHub 主源与 CNB 镜像分别使用自己的 `catalog/icons/`），校验大小和 SHA-256 后按摘要缓存；缺失、下载或解码失败时回退为分类占位，不阻断目录浏览或 Mod 下载。

### 6.3 下载与状态

下载时流式写入临时文件，同时统计字节数并计算 SHA-256。只有大小和摘要都符合索引，才移到本地包缓存。每个包的记录至少包含：

- Mod id、版本、artifact id；
- 索引的 `revision`、包 URL、大小和 SHA-256；
- 下载时间、安装位置、安装器策略与结果；
- 是否由启动器安装、是否启用、是否应用到游戏。

建议显式区分这些状态：目录中可用、已下载、已安装、已启用、已应用、可更新。下载完成不等于已安装，已安装也不等于游戏已加载。

本地状态放在启动器的用户数据目录，例如 `%LOCALAPPDATA%\TongaPilot\mods\`，不要写进目录仓库，也不要默认写进游戏目录。

## 7. 安装与回滚合同

修改游戏文件前必须确认游戏和相关进程已经退出。所有策略先准备到暂存目录，确认计划可执行后再提交；提交失败时恢复旧文件、旧 `modlist.txt` 和旧状态。

### 7.1 fbmod / frosty-pack

`.fbmod` 只是资源包。将它下载到本地缓存不会让游戏加载它。实际生效需要 Frosty 创建或更新 Pack、编译并应用到游戏数据，通常产生 `ModData\<Pack>`。

启动器应提供一个受支持的 Frosty 适配层，固定兼容工具版本，记录 Profile、Pack 名称、启用顺序和工具返回结果。可以调用稳定的命令行接口，也可以集成兼容实现，但不应在未验证的情况下复制文件或猜测游戏目录。没有可用适配器时，应展示安装说明并把 Mod 标为“仅已下载”，不能显示“已生效”。

### 7.2 tonga-plugin / tonga-plugin

服务端插件 ZIP 的格式要求：

- 压缩包可以正常打开，且至少包含一个条目；
- 压缩包只有一个顶层目录，名称与 `install.pluginDirectory` 相同，所有文件都位于其中；
- 路径使用 `/` 分隔，不包含绝对路径、盘符、`..`、`.` 或空路径段；
- 目录内保留插件运行所需文件；
- 不包含符号链接、设备文件或其他特殊文件；
- 不把玩家的运行数据或作者本机配置作为覆盖目标。

启动器把内容解压到暂存区，检查后安装到 BFV 的 `plugins\<pluginDirectory>`。`registerInModList: true` 时维护 `plugins\modlist.txt`，按安装物的明确先后约束和 `defaultOrder` 提示排列，并保留用户原有条目；更新时保留插件运行数据、用户配置和已有手动安装，除非用户明确确认替换。只有服务端或房主需要这份插件，玩家客户端不自动安装。

如果目标目录存在不是启动器安装的文件，应视为“用户管理的插件”，不要静默接管或覆盖。

### 7.3 external-tool 与 manual-archive

只提供作者来源、说明和校验信息，由用户自行阅读和执行。启动器不得自动运行其中的可执行文件或脚本。可以将其加入“手动安装”列表，但不应显示为已由启动器验证或自动启用。

源码、说明和提示词等非安装资料应使用 4.6 的 `attachments`，不要为了展示或下载把它们登记为安装物。

### 7.4 一键流程

用户明确选择的流程可以是：

> 选择 Mod 或 Collection → 解析依赖、互斥与顺序 → 下载并校验 → 生成安装计划 → 用户确认应用 → 关闭游戏 → 适配器应用 → 启动游戏

不应在每次启动器启动时自动下载并应用所有目录内容。配置档用于冻结一组已选择和已排序的 Mod；切换配置档或采用 collection 前要检查依赖、互斥和顺序，应用失败时保留旧配置档。

## 8. 分类体系

分类是启动器的展示产品分类，不宣称是《战地 5》的官方分类。

| slug | 中文 | 责任范围 |
| --- | --- | --- |
| `weapons` | 武器与步兵 | 武器、配件、配备、弹药、兵种装备 |
| `vehicles` | 载具 | 载具、武器、乘员、槽位、操控与容量 |
| `maps-modes` | 地图与模式 | 地图变体、天气时间、目标出生点、模式规则 |
| `characters-cosmetics` | 角色与外观 | 阵营、角色、制服、皮肤、旗帜 |
| `gameplay` | 玩法与人机 | 人机、平衡、重生、进度、经济、综合机制 |
| `visual-audio` | 画面与音效 | 光照、贴图、模型替换、特效、声音、语音 |
| `ui-qol` | 界面与体验 | HUD、菜单、输入、易用性 |
| `server-tools` | 服务端与工具 | 服务端插件、管理工具、安装器与辅助程序 |

规则：

- 一个 Mod 只有一个主分类，其余侧面放标签；
- 分类名称和说明是数据，不写死在界面里；改显示名称不必移动文件；
- 启动器必须按索引动态显示分类，保留本地分类字段并可增量更新；新增分类不应要求升级启动器；
- 启动器遇到未知分类时使用 `other` 分组并保留原 slug，不能丢弃 Mod；
- 空分类可以存在，但不要为了凑分类创建没有内容的 Mod；
- 综合整合包不等于一种技术类型，使用独立的 Collection 表达，不新增一个与全部分类并列的“整合包”主分类。

当前没有 `other` 分类源条目；它是启动器对未知分类的保底展示，不应写入正常 Mod 的 `category`。

## 9. 安全、权利与使用边界

- SHA-256 和 HTTPS 校验只能帮助发现损坏、替换和中间链路问题。目录本身被篡改时，摘要也会一起改变；它不是发布者真实性证明。需要更强保证时，增加独立托管或离线分发的清单签名，而不是在仓库内自签自验。
- 不在清单中存放令牌、Cookie、账号信息、个人路径或联系信息。
- 不自动运行下载的可执行文件、脚本和插件配置片段。服务端插件会在服务器上执行代码，安装前必须让用户知道来源和权限。
- 第三方 Mod 的许可证、署名和再分发授权独立于本仓库的 GPLv3。未获授权的资源不能因为“只是列一个地址”就默认可以收录。
- `icon` 缩略图取自 Mod 图标，仍受对应 Mod 作者的权利和许可约束；它只用于目录展示，不构成对 Mod 内容或游戏资源的再分发授权。
- 启动器和 Mod 只允许用于 TONGA 服务器与已获得授权的私有局域网环境，禁止用于官方服务器或官方社区服务器；仓库不提供绕过反作弊或访问控制的能力。
- 日志和错误报告在公开前应隐藏本机路径、IP、账号和令牌。

## 10. 演进

`schemaVersion` 只在不兼容变更时递增。当前 `schemaVersion: 1` 尚未发布；在首次公开承诺前可以直接在本版本内定稿安装物关系与 collection 结构，一旦公开依赖，再改变字段语义、声明对象或安全约束就必须提升主版本，不能让旧启动器静默忽略。启动器必须拒绝不认识的未来主版本，不能猜测含义。

建议分阶段实现启动器改造：

1. 目录读取、缓存、分类与详情，只展示和下载，不修改游戏；
2. 下载校验、本地包缓存、已下载/已安装状态分离；
3. 服务端插件安装与回滚；Frosty 适配器完成客户端资源包的应用；
4. 配置档、依赖/互斥/顺序规划、collection、更新与回退；
5. 需要时再增加索引签名、远程文件可用性定时检查和更大尺寸的截图/预览图分发。

在此之前，先把目录内容和校验流程稳定下来，比在启动器里硬编码 Mod 地址更重要。
