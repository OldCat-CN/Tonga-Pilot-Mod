# Mod 作者提交指南

本文面向准备向 Tonga-Pilot Mod 目录提交作品的 Mod 作者，说明安装包的发布要求、`mod.json` 的填写方法、本地检查流程和 Pull Request 的提交方式。

English: [MOD_AUTHOR_GUIDE.en.md](MOD_AUTHOR_GUIDE.en.md)

字段和关系的完整定义以 [`schemas/mod.schema.json`](../schemas/mod.schema.json)、[架构说明](ARCHITECTURE.md)和 [`scripts/catalog_lib.py`](../scripts/catalog_lib.py) 为准。本指南说明作者应如何满足这些规范；它不改变数据结构，也不代表维护者已对某个 Mod 完成安全、权利或游戏内验证。

## 1. 提交范围与前提

本仓库只收录《战地 5》TONGA 私人服务器和已获授权的局域网环境使用的 Mod。不要提交面向官方服务器或官方社区服务器的内容，也不要提交反作弊、访问控制或使用条款绕过工具。

本仓库的 GPLv3 不会自动覆盖你提交的 Mod，也不会授予游戏资源的再分发权；你仍须确认并声明自己的许可与权利依据。

提交前准备以下信息：

- 可用于识别作者的署名；
- Mod 的真实来源页面，以及许可证名称和许可证地址；
- 第三方内容的再分发或使用依据。没有明确授权时不要提交，也不要编造许可证；
- 实际测试过的 BFV 数据版本、Frosty 版本、启动器版本和已知限制；
- 已上传到固定 HTTPS 地址的安装包，以及最终文件的真实字节数和小写 SHA-256。

**安装包不提交到 `main`。** 仓库只保存元数据、固定下载地址、字节数和 SHA-256。GitHub Release 可以作为文件存储，但请记住：[CNB 镜像](../.github/workflows/sync-to-cnb.yml)只镜像 Git 分支和标签，不镜像 GitHub Release 附件。需要 CNB 用户直接下载时，请自行提供其他固定文件地址。

## 2. 选择安装物类型

一个 Mod 可以包含多个安装物，例如一个客户端资源包和一个服务端插件。每个安装物都必须使用下表中固定的类型、目标和安装策略组合。

| `kind` | `target` | `install.strategy` | 提交内容 |
| --- | --- | --- | --- |
| `fbmod` | `client` | `frosty-pack` | 客户端 `.fbmod` 资源包，由启动器的 Frosty 适配层处理 |
| `tonga-plugin` | `server` | `tonga-plugin` | 服务端插件 ZIP，解压到 `plugins` 并可选登记 |
| `external-tool` | `none` | `manual` | 需要用户自行安装或运行的外部工具 |
| `manual-archive` | `none` | `manual` | 无法可靠自动安装的压缩包 |

不要把 `.fbmod` 标成服务端插件，也不要把普通压缩包标成能自动安装的客户端资源包。`target: none` 的手动安装物只作展示，启动器不能保证启用或检查实际启用状态。

`fbmod` 缓存到本地不会让它生效。实际使用需要 Frosty 创建或更新 Pack、编译并应用到游戏数据。不要只依据“文件能解压”宣称游戏内已验证。

## 3. 先发布不可变的安装包

1. 在 GitHub Release、对象存储或其他你可控制的 HTTPS 文件服务上传最终文件。
2. 为一个版本固定一个下载地址。上传新内容时不要覆盖同版本旧文件，也不要删除仍需用于回退的旧版本文件。
3. 发布**已上传的最终字节**对应的文件大小和 SHA-256，不要使用编译前文件、占位值或估算值。
4. 用实际下载到的最终文件复查一次，确认地址、大小和摘要没有变化。

Windows PowerShell 可以这样取得文件大小与摘要：

```powershell
(Get-Item .\dist\my-mod-1.0.0.fbmod).Length
(Get-FileHash .\dist\my-mod-1.0.0.fbmod -Algorithm SHA256).Hash.ToLowerInvariant()
```

在 Linux 或安装了 GNU coreutils 的环境中可以使用：

```bash
stat --printf='%s\n' ./dist/my-mod-1.0.0.fbmod
sha256sum ./dist/my-mod-1.0.0.fbmod
```

安装包内容一旦修改，就发布新的 Mod 版本、新的地址和新的校验值。`version` 使用 SemVer，例如 `1.2.0` 或 `1.3.0-beta.1`。

## 4. 创建清单文件

先在 fork 中创建候选分支，例如 `git switch -c mod/my-mod`，再把清单放到唯一允许的位置：

```text
mods/<category>/<id>/mod.json
```

- 目录中的 `<category>` 必须与清单的 `category` 完全一致；
- 目录名 `<id>` 必须与清单的 `id` 完全一致；
- `id` 只使用小写英文、数字和连字符，格式为 `^[a-z0-9]+(?:-[a-z0-9]+)*$`，长度 2 到 64；
- `id` 是稳定身份，创建或收录后不要复用。需要改变主分类时，移动目录但保留原来的 `id`；
- 每个 Mod 只选择一个主分类，其他侧面用 `tags` 表达。

从以下模板之一开始，而不是直接修改模板文件本身：

- [`templates/fbmod-mod.json`](../templates/fbmod-mod.json)
- [`templates/tonga-plugin-mod.json`](../templates/tonga-plugin-mod.json)
- 同时包含客户端和服务端安装物时，可以从任一模板开始并增加 `artifacts[]` 条目。

模板中的示例域名、`size: 1`、全零 SHA-256、示例文本和示例兼容范围都必须替换。`$schema` 只是编辑器提示，生成索引时会移除。

主分类可选值及适用范围见 [`catalog/categories.json`](../catalog/categories.json) 和[架构说明的分类体系](ARCHITECTURE.md#8-分类体系)。`other` 只是启动器遇到未来分类时的展示保底，不能用于正常清单。

## 5. 填写 Mod 级元数据

Schema 要求清单至少包含 `schemaVersion`、`id`、`version`、`name`、`summary`、`category`、`authors`、`license`、`source`、`updatedAt` 和 `artifacts`。为了形成可用的提交，作者还应填写 `description`、`tags`、`channel`、`maturity` 和 `compatibility`。不要因为某个字段在 Schema 中可选，就把它留成没有意义的占位内容。

### 5.1 身份、展示与分类

| 字段 | 要求 |
| --- | --- |
| `schemaVersion` | 当前固定为 `1` |
| `id` | 稳定 slug，与目录名一致，不复用 |
| `version` | SemVer |
| `name` | `zh-CN` 与 `en` 均非空，各不超过 100 个字符 |
| `summary` | `zh-CN` 与 `en` 均非空，各不超过 500 个字符 |
| `description` | 说明改动、安装方式、限制和测试范围；可选中英文各不超过 10000 个字符 |
| `category` | 八个正式分类之一，与目录分类一致 |
| `tags` | 最多 12 个唯一的小写 slug，每个不超过 32 个字符 |

中文内容不能只写一句“见英文”，英文内容也不能留空或照抄占位文本。描述要说明 Mod 实际改变了什么，以及使用者需要知道的限制。

### 5.2 作者、权利与版本记录

- `authors`：至少一个不重复的非空署名，最多 100 个字符；不要填写无法识别的占位名称。
- `license`：必须有 `name` 和 HTTPS `url`；能对应 SPDX 标识时可填写 `spdx`。`url` 不能使用占位域名。
- `source`：必须有真实的 HTTPS 来源地址；可以附加 `source.revision` 标识具体提交或版本。
- `homepage`：可选，但填写时必须是真实 HTTPS 地址。
- `updatedAt`：必要的 RFC 3339 时间，必须带时区，例如 `2026-08-01T12:00:00Z`。
- `publishedAt`：可选的首次发布时间，格式同上。
- `channel`：建议填写 `stable` 或 `beta`。
- `maturity`：建议按实际验证程度填写 `experimental`、`tested` 或 `stable`。

`stable` 通道或 `stable` 成熟度不是自动验证结果。不要因为准备提交到 `main` 就把未测试内容写成稳定版本。

### 5.3 兼容范围与测试声明

`compatibility` 记录作者实际验证过的范围：

- `bfvDataHeads`：实测过的 BFV 数据版本，使用数字字符串；
- `frostyVersions`：实测过的 Frosty 版本，例如 `1.0.6.3`；客户端资源包应特别写明；
- `pilot`：启动器版本约束，使用与安装物关系相同的 SemVer 约束语法；
- `notes`：范围之外的已知风险、未覆盖的组合和环境限制，中英文都必须填写。

只写确实测试过的版本。没有测试过的组合不要写成保证，也不要编造数据版本、Frosty 版本或启动器版本。安装物可以单独提供 `compatibility`；启动器按字段用安装物声明覆盖 Mod 级声明，数组是整项替换而不是追加。客户端与服务端需要不同范围时，应在对应安装物上分别声明。

## 6. 填写安装物与打包

每个 `artifacts[]` 条目同时描述一个可下载文件和它的安装方式。

### 6.1 每个安装物都要填写

- `id`：Mod 内唯一的小写 slug，最长 32 个字符；
- `kind`、`target` 和 `install`：必须符合第 2 节的固定组合；
- `fileName`：只写文件名，不包含 `/`、`\` 或路径，也不能是 Windows 保留名、控制字符或结尾为空格/点；
- `url`：最终文件的固定 HTTPS 绝对地址，不包含用户名或密码；
- `size`：最终文件的精确字节数；
- `sha256`：最终文件的 64 位小写十六进制摘要，不能是全零占位值；
- `requires`、`recommends`、`incompatible`、`loadAfter`、`loadBefore`：每个安装物都必须声明，没有关系时使用空数组 `[]`；
- `defaultOrder`：同作用域内的默认顺序提示，范围为 0 到 10000。

`fbmod` 的 `fileName` 必须以 `.fbmod` 结尾，`tonga-plugin` 的 `fileName` 必须以 `.zip` 结尾。

### 6.2 客户端 `.fbmod`

```json
{
  "id": "client-package",
  "kind": "fbmod",
  "target": "client",
  "install": {
    "strategy": "frosty-pack"
  }
}
```

提交前应在获授权的测试环境中完成实际 Frosty 流程，并在清单里记录测试过的 Frosty 和数据版本。仓库检查不能代替 Frosty 编译、应用或游戏内测试，也不会声称“复制 `.fbmod` 就能加载”。

### 6.3 服务端插件 ZIP

```json
{
  "id": "server-package",
  "kind": "tonga-plugin",
  "target": "server",
  "install": {
    "strategy": "tonga-plugin",
    "pluginDirectory": "my-plugin",
    "registerInModList": true
  }
}
```

服务端插件 ZIP 必须满足：

- ZIP 文件可以打开，且至少包含一个条目；
- 只有一个顶层目录，并且目录名严格等于 `install.pluginDirectory`；
- 文件和目录都位于这个顶层目录内；
- 路径使用 `/` 分隔，不使用绝对路径、盘符、`..`、`.` 或空路径段；
- 不包含符号链接、设备文件或其他特殊文件；
- 不包含玩家运行数据、作者本机配置、日志或密钥，也不以覆盖这些文件为目标。

`pluginDirectory` 使用与 Mod `id` 相同的小写 slug 规则。`registerInModList: true` 时，启动器会按安装物的明确顺序关系维护 `plugins\modlist.txt`，同时保留用户已有条目。它不表示其他 Mod 可以覆盖该插件的数据或配置。

### 6.4 手动安装内容

`external-tool` 和 `manual-archive` 必须提供中英文 `install.instructions`。启动器只展示来源、校验信息和步骤，不会自动执行其中的脚本或可执行文件。说明必须写明用户需要自行完成的动作和风险，不要把它描述成已经过自动验证。

## 7. 声明依赖、互斥与加载顺序

关系挂在具体安装物上，目标使用 `{ "mod", "artifact", "version" }` 三元组：

```json
{
  "mod": "base-mod",
  "artifact": "client-package",
  "version": ">=1.0.0 <2.0.0"
}
```

目标必须：

- 已存在于提交后的目录中；依赖其他新 Mod 时，要在同一个候选分支和 PR 中一并加入；
- 与来源使用相同的 `target` 和 `install.strategy`；
- 不是来源自身；
- 在同一关系数组中不重复；
- 使用当前目录中存在的版本。仓库只提供每个 Mod 的当前版本，不能依赖历史版本或自动降级。

`version` 支持 `*`、单个精确版本（可写 `=1.0.0`），或由空格分隔且必须全部满足的比较器，例如 `>=1.0.0 <2.0.0`。不支持 `||`、`^`、`~`、部分版本通配和连字符范围。预发布版本按 SemVer 优先级比较。

各项语义：

- `requires`：目标缺失或当前版本不满足约束时阻止启用；当前目录版本必须已经满足约束；
- `recommends`：可选建议，不会自动安装，也不阻止启用；
- `incompatible`：硬互斥，对称且不传递。每一项还必须包含中英文 `reason` 和 `resolution`（`choose-one`、`compatibility-patch` 或 `unknown`）；
- `loadAfter` / `loadBefore`：只有两个安装物都启用且目标版本在声明范围内时才生效，不隐含安装对方；
- `defaultOrder`：只是同作用域内的默认顺序提示，数字越小越靠前；并列时启动器按 Mod id、artifact id 稳定排序。

校验拒绝依赖环和顺序环，也拒绝“必需依赖同时构成硬互斥”的组合。默认顺序不能覆盖明确顺序，也不能解决硬互斥。修改相同文件或资源只是资源重叠信号，不等于硬互斥；不要把排序当作兼容保证。

## 8. 运行本地检查

清单必须先放到 `mods/<category>/<id>/mod.json`，检查脚本才会接受。在仓库根目录执行：

```powershell
python -m pip install -r requirements-dev.txt
python scripts/build_catalog.py
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json --package client-package=dist/my-mod-1.0.0.fbmod
```

示例中的 `dist/` 只是本地构建目录。`--package` 只读取指定文件，不会把它加入 Git；提交 PR 前仍应确认安装包没有被跟踪。

服务端插件示例：

```powershell
python scripts/check_mod_submission.py mods/server-tools/my-plugin/mod.json --package server-package=dist/my-plugin-1.0.0.zip
```

一个 Mod 有多个安装物时重复传入 `--package`。PowerShell 的命令换行符是反引号 `` ` ``：

```powershell
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json `
  --package client-package=dist/my-mod-1.0.0.fbmod `
  --package server-package=dist/my-mod-1.0.0.zip
```

只检查元数据、索引和关系时可以不传 `--package`，但这样不会核对本地文件：

```powershell
python scripts/check_mod_submission.py mods/gameplay/my-mod/mod.json
```

脚本会执行以下检查并在失败时返回非零退出码：

1. 清单位于规定的目录结构，且内容是合法 JSON；
2. 复用仓库的完整校验规则，检查 Schema、分类、目录名、ID、占位值、关系、版本约束、互斥、顺序、Collection 和跨文件引用；
3. 确认 `catalog/index.json` 与重新生成的结果逐字节一致；
4. 如果传入 `--package ARTIFACT_ID=PATH`，检查该安装物存在、本地文件存在且为普通文件、文件实际大小和 SHA-256 与清单一致；
5. 对 `tonga-plugin` 检查 ZIP 顶层目录、`pluginDirectory`、路径和特殊文件合同。

需要先运行 `python scripts/build_catalog.py`，再运行检查脚本。修改任何源文件后，索引都可能过期，应重新生成并复查。

脚本不会联网下载 `url` 指向的文件，不会执行或解包安装包内容，不会验证 Frosty 结果、权利状态、安全性或游戏内行为。这些内容仍由作者声明、维护者审阅和实际测试记录负责。

需要完整模拟 CI 时，再在仓库根目录执行：

```powershell
python scripts/validate_catalog.py
python scripts/build_catalog.py --check
python -m unittest discover -s tests -v
```

## 9. 提交 Pull Request

提交前确认工作区只包含预期变更：

- 新增或更新的 `mods/<category>/<id>/mod.json`；
- 重新生成的 `catalog/index.json`；
- 如有必要，新增或更新相关的 `collections/<id>/collection.json`。

不要在提交中包含安装包、日志、缓存、解压后的插件目录、令牌、Cookie、账号、个人路径或私钥。

在有提交权限的 fork 分支中，只暂存清单和生成的索引；示例：

```powershell
git add mods/gameplay/my-mod/mod.json catalog/index.json
git commit -m "feat(mod): add my-mod 1.0.0"
git push -u origin mod/my-mod
```

如同时添加 Collection，再把对应的 `collections/<id>/collection.json` 加入暂存区。随后在 GitHub 上创建 Pull Request。

PR 描述至少写明：

- Mod id、版本、主分类和安装物类型；
- 作者、来源、许可证及再分发依据；
- 实际测试过的 BFV 数据版本、Frosty 版本、启动器版本和已知限制；
- 每个安装包的固定地址、大小、SHA-256，以及本地检查执行情况；
- 依赖、互斥和加载顺序的简要说明，尤其是引用同一 PR 中其他 Mod 的部分；
- 尚未验证的风险或需要维护者重点确认的事项。

CI 会运行目录校验、索引过期检查和单元测试。校验通过只说明格式、引用和声明自洽，不表示安装包已经通过安全审计、权利确认或游戏内验收。合并前仍可能需要维护者审阅或作者补充证据。

## 10. 后续更新与回退

- 修改已发布包的字节：发布新的 `version` 和新地址，更新 `size`、`sha256` 和必要的兼容说明，不覆盖旧文件；
- 只修改说明、链接或关系：更新 `updatedAt`，重新生成索引，并在 PR 中说明变化；
- 不再维护或需要从目录移除：保留旧版本文件，先与维护者确认目录变更，不要通过改写旧摘要来“修复”问题；
- 任何情况下都保留用户回退所需的历史文件，并让清单与实际可下载文件保持一致。

## 11. 提交前检查清单

- [ ] 安装包位于固定 HTTPS 地址，没有提交进 Git；
- [ ] `size` 和 `sha256` 来自最终发布文件，且没有占位值；
- [ ] 中文和英文名称、简介、说明与适用范围都已填写；
- [ ] 作者、来源、许可证和再分发依据真实可核验；
- [ ] `category`、`id` 与目录名一致，`id` 没有复用；
- [ ] 每个安装物都有完整关系字段和唯一的 `id`；
- [ ] 关系目标存在、作用域一致，版本约束由当前目录满足；
- [ ] `incompatible` 有中英文原因和 `resolution`，没有与必需依赖冲突；
- [ ] 服务端 ZIP 只有一个名为 `pluginDirectory` 的顶层目录，且路径安全；
- [ ] `python scripts/build_catalog.py` 已运行，索引没有过期；
- [ ] `check_mod_submission.py` 对最终清单和本地包检查通过；
- [ ] 没有把校验通过描述为游戏内验证、安全审计或官方认可。
