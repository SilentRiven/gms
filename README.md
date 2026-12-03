# God of Magic Simulator / 法神模拟器

一款以文字叙事、时间管理和构筑决策为核心的 Web 文字 SLG 肉鸽人生模拟器。

玩家扮演一名加班猝死的程序员，获得创造神赋予的“大创造术”，在完整人生中学习魔法、冒险升级、处理邪神倒计时，并走向不同的人生结局与世界结局。

## 当前进度

- 核心玩法与数值设计：[memory/design-god-of-magic-simulator.md](memory/design-god-of-magic-simulator.md)
- 内容数据规范：[content/README.md](content/README.md)
- 可运行内容样例：[content/examples/sample-content.yaml](content/examples/sample-content.yaml)

## 运行纵切片

```bash
uv run gms-web
```

打开 http://127.0.0.1:8000。

当前纵切片已包含：

- 选择出生地
- 初始魔法天赋 5 选 1
- 月度行动：冥想、研习、冒险
- 系统商店：永久战力道具与属性魔药
- 第一邪神涅瑟拉的异兆与历史投影
- 封印、驱逐、上报、战斗四种解决入口
- 邪神降临生存判定
- 人生结局 + 世界结局组合展示

## 内容校验

```bash
uv run gms-validate-content content/
```

## 测试

```bash
uv run --extra dev python -m unittest discover -s tests -v
```

## Documentation

- [Development guide](DEVELOPMENT.md)
- [Contributing guide](CONTRIBUTING.md)
- [Documentation index](docs/README.md)
- [Approved game design](memory/design-god-of-magic-simulator.md)
- [Development roadmap](memory/development-roadmap.md)
