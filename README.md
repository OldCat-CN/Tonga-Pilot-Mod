<h1 align="center">
  <img src="assets/branding/launcher-icon.svg" alt="Tonga-Pilot 图标" width="78" height="78"> <img src="assets/branding/tonga-pilot-mod-wordmark.svg" alt="TONGA PILOT MOD" height="78">
</h1>

<p align="center">面向《战地 5》TONGA 生态的 Mod 目录与分发规范，为 <a href="https://github.com/OldCat-CN/Tonga-Pilot">Tonga-Pilot</a> 启动器提供可校验、可分类、可扩展的一键获取基础。</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue.svg" alt="GPL-3.0 license"></a>
  <img src="https://img.shields.io/badge/catalog%20schema-v1-22c55e.svg" alt="Catalog schema v1">
  <a href="https://github.com/OldCat-CN/Tonga-Pilot-Mod/actions/workflows/validate-catalog.yml"><img src="https://github.com/OldCat-CN/Tonga-Pilot-Mod/actions/workflows/validate-catalog.yml/badge.svg?branch=main" alt="Validate catalog"></a>
  <img src="https://img.shields.io/badge/for-Tonga--Pilot-f59e0b.svg" alt="For Tonga-Pilot">
</p>

<p align="center">
  <strong>简体中文</strong> | <a href="README.en.md">English</a>
</p>

> [!NOTE]
> **当前状态**：仓库已具备分类、Mod 与 Collection 的 Schema、安装物级依赖/互斥/顺序约束、索引生成器、CI 校验和发布规范。目前已收录 15 个客户端 Mod（UV V3 3 个、勒热夫 V1 2 个、炮击信号枪 V1 2 个、BFV 3635338 合集 8 个），尚无 Collection。Tonga-Pilot 的 Mod 分类页面与安装器仍待接入；本仓库本身不会安装 Mod，也不会修改游戏文件。

## 这是什么

- **一份机器可读目录**：启动器只读取一个 [`catalog/index.json`](catalog/index.json)，不需要克隆仓库或枚举文件夹。
- **一套可校验的数据契约**：每个 Mod 在 `mods/<分类>/<id>/` 中维护清单，推荐组合在 `collections/<id>/` 中维护清单；CI 检查分类、版本、安装物级依赖、互斥、顺序、文件名、下载信息和索引是否一致。
- **一个清晰的分发边界**：元数据留在 `main`，安装包放在 HTTPS 地址；下载地址可以随发布迁移更新，同一版本的包内容、大小与 SHA-256 保持不变，启动器下载后按选定索引快照校验。
- **一套可回退的规则**：区分“已下载、已安装、已启用、已应用”，安装失败时恢复旧文件和旧配置。
- **一份中英文社区规范**：分类、Mod 名称、简介和兼容性说明都可同时提供中文与英文。

这个仓库不包含启动器源码、Frosty 运行时、TONGA 二进制或游戏本体。

## 分类

分类用于浏览，安装方式另行描述。一个 Mod 只属于一个主分类，跨领域信息用标签表达。

| 分类 | 适合放什么 |
| --- | --- |
| **武器与步兵** | 步兵武器、配件、配备、弹药与兵种装备 |
| **载具** | 新载具、载具武器、乘员与槽位、操控、装备和容量 |
| **地图与模式** | 地图变体、天气与时间、目标与出生点、模式规则 |
| **角色与外观** | 阵营、角色、制服、皮肤、旗帜和外观替换 |
| **玩法与人机** | 人机、平衡、重生、进度、经济和综合机制 |
| **画面与音效** | 光照、贴图、模型替换、特效、音效和语音 |
| **界面与体验** | HUD、菜单、输入、界面和易用性改进 |
| **服务端与工具** | 服务端插件、管理工具、安装器和辅助程序 |

综合整合包使用独立的 Collection 表达，不作为并列的主分类。完整分类标识见 [`catalog/categories.json`](catalog/categories.json) 与[架构说明](docs/ARCHITECTURE.md#8-分类体系)。

## 安装物类型

| 类型 | 目标 | 启动器如何处理 |
| --- | --- | --- |
| `fbmod` → `frosty-pack` | 客户端 | 经支持的 Frosty 适配层创建 Pack、编译并应用；缓存文件本身不等于生效 |
| `tonga-plugin` → `tonga-plugin` | 服务端 | 校验 ZIP，解压到 `plugins`，按需维护 `modlist.txt`；玩家客户端无需安装 |
| `external-tool` → `manual` | 无 | 只展示来源、说明和校验信息，由用户自行安装与运行 |
| `manual-archive` → `manual` | 无 | 无法可靠自动安装的压缩包，不伪装成自动安装 |

一个 Mod 可以同时声明客户端资源包和服务端插件。启动器必须分别解析、分别安装，并分别处理失败与回滚。

## 仓库结构

```text
.
├─ catalog/
│  ├─ categories.json          # 分类源：名称、说明、顺序
│  ├─ icons/                   # 可选的方形 PNG 缩略图
│  └─ index.json               # 生成产物：启动器唯一读取入口
├─ mods/
│  └─ <category>/<mod-id>/
│     └─ mod.json              # 维护者编写的 Mod 清单
├─ collections/
│  └─ <collection-id>/
│     └─ collection.json       # 维护者编写的推荐组合
├─ schemas/
│  ├─ categories.schema.json
│  ├─ mod.schema.json
│  ├─ collection.schema.json
│  └─ catalog.schema.json
├─ scripts/
│  ├─ validate_catalog.py      # 校验源文件
│  ├─ build_catalog.py         # 生成索引；--check 检查是否过期
│  ├─ check_mod_submission.py  # 作者提交前检查单个 Mod 和本地安装包
│  └─ sync_releases_to_cnb.py  # 同步已发布的 GitHub Release 和附件到 CNB
├─ templates/                  # Mod、服务端插件与 Collection 模板
├─ tests/                      # 离线校验与生成测试
├─ docs/                       # 中英文架构说明与作者指南
└─ .github/workflows/          # 目录校验与 CNB 镜像
```

## 发布一个 Mod

1. 将安装包上传到 HTTPS 地址，并在本地保留最终文件用于检查。
2. 复制 [`templates/fbmod-mod.json`](templates/fbmod-mod.json) 或 [`templates/tonga-plugin-mod.json`](templates/tonga-plugin-mod.json)，放到 `mods/<category>/<id>/mod.json`。目录名必须与清单的 `category`、`id` 一致。
3. 填写中英文名称与简介、作者、来源、许可证，以及安装包地址和安装方式；有依赖、互斥或顺序关系时再填写对应字段。替换模板中的全部示例域名和占位文本。可选提供 `catalog/icons/<id>.png` 方形缩略图并在清单中填写 `icon`；作者原始使用说明、源码包、AI 提示词、署名或校验清单等非安装资料可另传为 HTTPS 文件，并在可选的 `attachments` 中登记。要求见[模组作者提交指南](docs/模组作者提交指南.md)。需要提供固定推荐组合时，按 [`collections/README.md`](collections/README.md) 另行添加 collection，不要用分类代替。
4. 在仓库根目录执行：

```powershell
python -m pip install -r requirements-dev.txt
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json --package dist/my-mod-1.0.0.fbmod --update-package-metadata
python scripts/build_catalog.py
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json --package dist/my-mod-1.0.0.fbmod
python scripts/validate_catalog.py
python scripts/build_catalog.py --check
python -m unittest discover -s tests -v
```

`--update-package-metadata` 只回填最终文件的大小和 SHA-256。正常检查还会校验索引、服务端 ZIP 结构等；`--package` 在文件名唯一匹配时可省略安装物 id。完整用法见[模组作者提交指南](docs/模组作者提交指南.md)。

5. 提交 Pull Request。不要手工编辑 `catalog/index.json`；它只由生成脚本维护。

服务端插件的 ZIP 必须只有一个顶层目录，目录名等于清单里的 `install.pluginDirectory`；路径使用 `/`，不能带绝对路径、盘符、`..`、`.`、空路径段、符号链接或特殊文件。字段和打包约定见[架构说明](docs/ARCHITECTURE.md#7-安装与回滚合同)。

## 启动器如何读取

启动器应通过静态文件获取 `catalog/index.json`，使用 `ETag` / `If-None-Match` 缓存，校验 `schemaVersion` 与 `revision` 后整体替换缓存。列表只使用一份完整索引；下载时始终采用该选定索引快照中的地址、大小和哈希，不在下载途中重新读取 `main`。后续快照可以更新下载地址，但不能改变同一版本的包内容和摘要。

CNB 镜像的静态索引入口为 `https://cnb.cool/OldCat-CN/Tonga-Pilot-Mod/-/git/raw/main/catalog/index.json`；主源失败时可回退到该完整快照，但不得把不同来源的分类、Mod 和下载地址拼接使用。启动器应从索引动态读取分类与本地化名称；遇到新增分类、未知渠道或未知安装类型时保留可展示内容，只把明确支持的安装组合交给自动处理，不因未来扩展拒绝整份目录。未知的 `schemaVersion` 仍应拒绝并提示更新启动器。

每个 Mod 可以带一个可选的 `icon` 方形缩略图（96×96 PNG，最大 128×128、不超过 256 KiB）。`icon.path` 相对于 `catalog/index.json` 所在地址解析，因此使用 CNB 镜像时缩略图也从 CNB 加载；清单必须记录实际文件的大小和 SHA-256。启动器应只在卡片可见时按需加载、按摘要缓存，缺失或加载失败时继续显示分类占位，不要为此下载安装包或改为请求原始大图。

每个 Mod 还可以在顶层声明可选的 `attachments[]`，用于展示和直接下载作者的原始说明、源码包、AI 提示词、模型署名或校验清单等资料。每项包含稳定 `id`、`role`（`guide`/`source`/`prompt`/`attribution`/`checksum`/`other`）、中英文 `title`、`fileName`、HTTPS `url`、`size` 和 `sha256`，可选 `description`、`language`、`contentType`。启动器应在详情页的独立“附件/文档”区显示并校验下载，不自动打开或执行，不将其作为安装物、启用状态、依赖或 Collection 成员。附件原件放在 Release 等 HTTPS 地址，不提交到 Git；迁移附件地址时保持文件内容和摘要不变。

安装物可以带可选的 `releaseTag`，记录该安装包所在的 Release 标签，例如 `uv-v3`。GitHub/CNB Release 下载地址必须填写与 URL 中标签一致的 `releaseTag`；同一 Release 的多个 Mod 使用相同标签。该字段只用于识别发布包和分组排序，不改变安装包地址、大小、摘要或安装规则；迁移安装包到另一 Release 时，应同步更新 `url` 和 `releaseTag`。旧启动器忽略该字段，没有该字段的旧目录仍可读取。

启动器不应在每次启动时克隆目录或下载全部 Mod。推荐流程是：

> 浏览分类 → 选择 Mod 或 Collection → 解析依赖、互斥与顺序 → 下载并校验 → 确认应用 → 关闭游戏 → 通过适配器安装 → 启动游戏

## 文档与协作

- [模组作者提交指南](docs/模组作者提交指南.md)：从打包、填写清单到本地检查和 PR 的完整流程
- [Mod 目录说明](mods/README.md)：提交前需要检查的事项
- [Collection 目录说明](collections/README.md)：推荐组合的成员、顺序和测试范围
- [兼容性优化方案](docs/Mod兼容性优化方案.md)与[启动器交接说明](docs/启动器兼容性交接说明.md)：设计与后续启动器边界
- [AGENTS.md](AGENTS.md)：面向自动化协作者与维护者的操作约束
- [GitHub 仓库](https://github.com/OldCat-CN/Tonga-Pilot-Mod) · [CNB 镜像](https://cnb.cool/OldCat-CN/Tonga-Pilot-Mod)

提交前请确认：没有提交安装包或运行数据；没有占位 URL、占位哈希或捏造的测试范围；第三方 Mod 有明确的来源和许可证；中英文说明都已更新。

## 使用边界与许可

### 非官方项目

Tonga-Pilot-Mod 是面向 Tonga-Pilot 启动器的 Mod 目录与分发规范项目。本仓库不是 Electronic Arts Inc.、DICE、Frosty 或 TONGA 的官方项目，也不代表其立场或获得其认可。《战地 5》、Frosty、TONGA、Tonga-Pilot 等名称、标识及相关素材的权利归各自权利人所有。

本仓库维护目录规范、Schema、脚本、文档以及 Mod/Collection 元数据，不包含游戏本体。仓库校验通过仅表示数据与引用自洽，不代表官方认可、安全审计或游戏内验证。

本仓库及其配套启动器仅允许用于 TONGA 服务器与已获得授权的私有局域网环境，严禁用于《战地 5》官方服务器或官方社区服务器。仓库不提供绕过反作弊、访问控制或服务条款的能力。

### 第三方内容与许可

本仓库原创的目录规范、Schema、脚本和文档采用 [GNU GPL v3.0](LICENSE)。第三方 Mod、插件、工具及其中的游戏资源、模型、贴图、音频、截图和商标归各自作者或权利人所有；本仓库的许可证不会自动覆盖第三方 Mod，也不会授予游戏资源的再分发权。

目录中的 `icon` 缩略图取自对应 Mod 的图标，`attachments` 则指向作者发布的原始资料；它们仍受对应作者的权利和许可约束，不由本仓库的 GPLv3 重新许可。

维护者会要求提交者提供作者、来源和许可信息。但仓库的自动校验不能替代对权利状态、安全性、兼容性或适用性的核验；收录或展示不代表背书、授权或保证持续可用。

### 使用风险

本仓库内容按“现状”提供，不保证目录、脚本、链接或第三方内容的准确性、完整性、持续可用性、兼容性、安全性或适用于特定目的。在适用法律允许的范围内，维护者对因使用或无法使用本仓库及第三方内容产生的损失不承担责任。本声明不排除或限制依法不得排除或限制的责任，也不改变 [LICENSE](LICENSE) 中 GPLv3 的条款。

### 权利通知

如您认为本仓库内容侵犯了您的著作权、商标权或其他合法权益，请通过 [GitHub Issues](https://github.com/OldCat-CN/Tonga-Pilot-Mod/issues) 联系我们，并注明“权利通知”。请提供：

- 涉及的具体仓库路径、文件名、清单条目或链接；
- 您主张的权利类型、权利依据，或足以识别作品及授权的信息；
- 涉嫌侵权的具体说明；
- 可接收回复的联系方式。

请勿在公开 Issue 中提交敏感信息；需要提交证明材料的，请先说明，由维护者提供私下渠道。

维护者会尽快核实。对于证据明确或继续展示风险明显的条目，将移除或停止展示相关清单、链接及由本项目托管的内容，并在必要时重新生成 `catalog/index.json`。信息不足时可能要求补充；如认为内容被错误移除，也可提供依据申请恢复。处理通知不视为对侵权主张的认可。对于不由本项目控制的第三方托管文件，本仓库只能移除或停止展示相关链接与元数据。
