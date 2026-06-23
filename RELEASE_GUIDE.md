# docstudio 发布指南(GitHub + PyPI)

本指南覆盖两件事:把项目传到 **GitHub**,以及把包发布到 **PyPI**。
PyPI 给出两种方式:**手动上传(twine)** 适合第一次、最直观;**GitHub Actions 自动发布(Trusted Publishing)** 适合长期维护,推一个 tag 自动发版、无需管理 token。

> 当前(2026)PyPI 已强制开启 **2FA(两步验证)**;官方推荐的自动发布方式是 **Trusted Publishing(基于 OIDC)**,不再需要把长期 token 存进 GitHub。

---

## 一、准备工作(只做一次)

1. 安装 git 与构建工具:
   ```bash
   python -m pip install --upgrade build twine
   git --version        # 确认 git 已安装
   ```
2. 填好 `pyproject.toml` 里的 GitHub 地址(把 `YOURNAME` 换成你的 GitHub 用户名):
   ```toml
   [project.urls]
   Homepage   = "https://github.com/YOURNAME/docstudio"
   Repository = "https://github.com/YOURNAME/docstudio"
   Issues     = "https://github.com/YOURNAME/docstudio/issues"
   ```
   作者名/邮箱(biaoli / biaoli@swufe.edu.cn)和 LICENSE 署名已填好。

---

## 二、上传到 GitHub

### 1. 在 GitHub 上新建空仓库
登录 https://github.com → 右上角 **+ → New repository** →
- Repository name 填 `docstudio`
- 选 Public(开源)或 Private
- **不要**勾选 "Add a README / .gitignore / license"(本地已有,避免冲突)
- 点 **Create repository**

### 2. 本地初始化并推送
在 `docstudio-py/` 目录下执行(把 `YOURNAME` 换成你的用户名):
```bash
cd docstudio-py
git init
git add .
git commit -m "docstudio 0.2.0"
git branch -M main
git remote add origin https://github.com/YOURNAME/docstudio.git
git push -u origin main
```
> 首次推送会要求登录。HTTPS 方式的"密码"要填 **Personal Access Token**(在 GitHub → Settings → Developer settings → Personal access tokens 生成),不是账号密码。也可以改用 SSH。

### 3. (可选)打版本 tag
后面要用自动发布的话,版本号通过 tag 触发:
```bash
git tag v0.2.0
git push origin v0.2.0
```

至此代码已在 GitHub 上。`.gitignore` 已配置好,`dist/`、`__pycache__/`、`.pypirc` 等不会被提交。

---

## 三、发布到 PyPI —— 方式 A:手动上传(twine)

最简单直接,第一次发版推荐先走这条。

### 1. 注册并开启 2FA
- 注册 https://pypi.org/account/register/ ,验证邮箱
- 账号设置里开启 **2FA**(用 Authenticator app,PyPI 现在强制要求)

### 2. 生成 API Token
PyPI → **Account settings → API tokens → Add API token**
- 首次发布该项目时还没有项目,Scope 选 **"Entire account"**
- 发布成功后,建议删掉这个,改生成一个只针对 `docstudio` 项目的 token
- token 形如 `pypi-AgEI...`,**只显示一次**,复制保存好

### 3. 构建并校验
```bash
cd docstudio-py
rm -rf dist build *.egg-info        # 清理旧产物(重要)
python -m build                     # 生成 dist/ 下的 .whl 和 .tar.gz
twine check dist/*                  # 应显示两个 PASSED
```

### 4. (推荐)先传 TestPyPI 试一次
TestPyPI 是独立站点,需另注册 https://test.pypi.org 并单独生成 token:
```bash
twine upload --repository testpypi dist/*
# 试装(TestPyPI 没有依赖包,用 extra-index 从正式 PyPI 取依赖)
pip install -i https://test.pypi.org/simple/ \
            --extra-index-url https://pypi.org/simple/ docstudio
```

### 5. 正式发布
```bash
twine upload dist/*
```
- 提示 username 时填 `__token__`(就是这八个字符)
- 提示 password 时粘贴你的 PyPI token(`pypi-...`)
- 成功后访问 https://pypi.org/project/docstudio/ 即可看到

### 6. 免输入(可选)
把凭据写进 `~/.pypirc`,以后 `twine upload` 不再手动输:
```ini
[pypi]
  username = __token__
  password = pypi-你的token

[testpypi]
  repository = https://test.pypi.org/legacy/
  username = __token__
  password = pypi-你的TestPyPI的token
```
> `.pypirc` 含密钥,**切勿提交到 git**(已在 .gitignore 中忽略)。

---

## 四、发布到 PyPI —— 方式 B:GitHub 自动发布(Trusted Publishing)

配置一次之后,**每次推一个 `vX.Y.Z` tag 就自动发版**,全程无 token。
仓库里已带好工作流文件:`.github/workflows/publish.yml`。

### 1. 在 PyPI 配置 Trusted Publisher
- 若项目**还没发布过**:PyPI → **Account settings → Publishing → Add a new pending publisher**
- 若项目**已存在**:进入项目页 → **Manage → Publishing → Add a new publisher**

填写(必须和仓库里的实际值一致):
| 字段 | 填什么 |
|---|---|
| PyPI Project Name | `docstudio` |
| Owner | 你的 GitHub 用户名(YOURNAME) |
| Repository name | `docstudio` |
| Workflow name | `publish.yml` |
| Environment name | `pypi` |

> 这几项和 `publish.yml` 里的 `environment: name: pypi`、文件名 `publish.yml` 必须对得上,否则 PyPI 会拒绝。

### 2. 触发发布
确保 `pyproject.toml` 的 `version` 是新版本号,然后:
```bash
git add -A && git commit -m "release 0.2.0"
git tag v0.2.0
git push origin main --tags
```
推送 tag 后,GitHub Actions 会自动:构建 → twine check → 通过 OIDC 认证 → 上传到 PyPI。
在仓库的 **Actions** 标签页可看运行日志;成功后 PyPI 项目页会显示该 workflow "last used"。

> 也可以不用命令行打 tag:在 GitHub 仓库 **Releases → Draft a new release**,新建一个 tag 形如 `v0.2.0` 并发布,同样会触发(本工作流以 tag 推送为触发条件)。

### 3. 自动发布同时生成数字签名
`gh-action-pypi-publish` 自 v1.11.0 起默认为每个分发文件生成 **PEP 740 数字证明(attestations)**,无需额外配置,供应链可追溯。

---

## 五、版本管理规则(重要)

- **PyPI 不允许覆盖已发布的版本号。** 任何内容改动(哪怕修个错别字)都必须升版本。
- 升版本:改 `pyproject.toml` 里的 `version`(同时 `docstudio/__init__.py` 的 `__version__` 也要同步)。
- 版本号遵循语义化:`主.次.补丁`(如 0.2.0 → 0.2.1 修 bug;→ 0.3.0 加功能;→ 1.0.0 稳定版)。
- 自动发布方式下,tag 名(`v0.2.1`)要和 `pyproject.toml` 的 `version`(`0.2.1`)对应。

---

## 六、常见报错

| 现象 | 原因 / 解决 |
|---|---|
| `File already exists` | 该版本号已发过 → 升版本再传 |
| `403 Invalid or non-existent authentication` | token 错 / username 没填 `__token__` |
| 自动发布 `not a trusted publisher` | PyPI 上 owner/repo/workflow/environment 任一项与实际不符 |
| `InvalidDistribution` / metadata 报错 | 跑 `twine check dist/*` 按提示修 `pyproject.toml` |
| 仓库未忽略 dist | 确认 `.gitignore` 存在且已生效 |

---

## 速查:第一次发版最短路径

```bash
# 1) 改好 pyproject.toml 的 YOURNAME，准备好 PyPI 账号+token
cd docstudio-py
rm -rf dist build *.egg-info
python -m build
twine check dist/*
twine upload dist/*        # username: __token__ ；password: pypi-...
# 2) 代码上 GitHub
git init && git add . && git commit -m "docstudio 0.2.0"
git branch -M main
git remote add origin https://github.com/YOURNAME/docstudio.git
git push -u origin main
```
之后想要"推 tag 自动发版",再按第四节配置一次 Trusted Publisher 即可。
