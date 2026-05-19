# 诛仙世界帮会联赛管理工具

一个基于 Python、CustomTkinter、tksheet 的帮会联赛数据管理桌面工具，支持 Excel 导入、成员/退帮名单管理、分团沙盘、权重配置、存档读写和数据导出。

## 运行

```powershell
pip install -r requirements.txt
python main.py
```

## 测试

```powershell
python -m unittest discover -s tests
python -m compileall -q main.py config.py services models ui utils tests
```

## 目录

- `main.py`：程序入口与日志初始化
- `models/`：成员、场次等数据模型
- `services/`：数据处理、Excel 导入导出、存档服务
- `ui/`：CustomTkinter 界面组件和面板
- `utils/`：通用格式化、场次名解析等工具函数
- `tests/`：核心业务规则的单元测试

## 维护约定

- 源码文件使用 UTF-8 编码。
- `build/`、`dist/`、日志、运行存档、缓存文件不纳入版本管理。
- 修改计分、存档、导入、成员统计逻辑后，先运行测试。

