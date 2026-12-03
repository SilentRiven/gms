# Debug Report: 邪神解决选项门槛未提示

**Date:** 2026-12-03  
**Status:** DONE

## Symptom

玩家在历史投影后点击“上报正神”，进入解决事件后继续点击“向正神教会递交异兆记录”，页面显示：

```text
当前条件不足：精神 ≥ 25
```

## Root Cause

UI 将四个邪神解决方式全部渲染为可点击，但其中“上报正神”的选项要求 `spirit >= 25`。玩家当前精神只有 10，因此引擎正确拒绝，但界面没有提前显示条件，也没有禁用不可用选项。

## Fix

- 引擎新增 `choice_available()` 和 `requirements_text()`。
- 解决方式列表现在显示每个分支的数值要求。
- 不满足条件的选项显示为“暂不可用”。
- 直接 POST 不可用分支时返回可读的中文条件提示。
- 解决事件入口在没有任何可用选项时也会被阻止。

## Evidence

```text
20 tests passed
```

新增回归测试：

- `test_resolution_choice_availability_checks_requirements`
- `test_resolution_requirements_are_shown_and_unmet_option_is_disabled`

## Files Changed

- `src/gms/game/engine.py`
- `src/gms/web/app.py`
- `src/gms/web/templates/play.html`
- `src/gms/web/templates/base.html`
- `tests/test_game_engine.py`
- `tests/test_web_app.py`

## Related

这是“内容条件存在，但界面没有呈现条件”的 UX 集成问题，不是数值判定错误。后续新增邪神解决分支时必须继续显示要求并禁用不可用选项。
