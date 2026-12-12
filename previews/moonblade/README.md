# 단월검 2.7

Spigot 1.12.2 · MagicSpells 3.5 · EffectLib 9.0

[스펠 파일](../../MagicSpells/spells-moonblade.yml)을 서버의 `plugins/MagicSpells/` 폴더에 설치하고 `/c reload` 후 `/c cast moonblade_give`로 새 검을 받습니다. 이전 월광검은 이름과 로어가 달라 인식되지 않을 수 있습니다. 동일한 내부 ID를 쓰는 파일은 한 개만 설치하세요.

## 월광과 위상 전환

지정한 공격을 맞히고 3초 안에 F를 누르면 다음 위상으로 넘어가면서 월광을 얻습니다. 연계 효과는 해당 월광을 새로 얻을 때 한 번만 발동합니다.

| 전환 | 적중 조건 | 추가 효과 |
|---|---|---|
| 초승 → 반월 | 비월 중·원거리 적중 (권장 5~7블록) | 월흔 최대 30초. 일반 우클릭을 제외한 공격에 참격 추가. 만월 진입 때 종료 |
| 반월 → 만월 | 직접 시전한 역류 2타 | 역류 한 번 더 시전 |
| 만월 → 삭 | 기본 공격 5타 | 조준한 적에게 월추 후 그림자 걸음 |
| 삭 → 초승 | 일섬 돌진 | 월영 5초. 삭 평타 추가 및 좌클릭 공격 속도 50% 증가 |

![위상 전환](f_cycle.gif)

## Shift+F 개기월식

네 월광을 소모해 시전 위치 중심으로 11회 공격합니다. 대상이 없어도 소모합니다. 56틱 뒤 단월에 진입하고, 600틱이 지나면 직전 위상으로 돌아옵니다. 단월에서는 F와 Shift+F가 잠깁니다.

![개기월식](eclipse.gif)

## 공격 미리보기

파란 윤곽은 플레이어, 빨간 윤곽은 적입니다. 입자의 크기와 잔상, 이동 경로는 모의 재생 결과입니다. 삭의 무월은 주변에 적이 있을 때의 경로를 표시합니다.

### 초승

**좌클릭**

![초승 좌클릭](crescent_l.gif)

**우클릭**

![초승 우클릭](crescent_r.gif)

**Shift+좌클릭**

![초승 Shift+좌클릭](crescent_sl.gif)

**Shift+우클릭**

![초승 Shift+우클릭](crescent_sr.gif)

**Shift 두 번**

![초승 Shift 두 번](crescent_ss.gif)

### 반월

**좌클릭**

![반월 좌클릭](half_l.gif)

**우클릭**

![반월 우클릭](half_r.gif)

**Shift+좌클릭**

![반월 Shift+좌클릭](half_sl.gif)

**Shift+우클릭**

![반월 Shift+우클릭](half_sr.gif)

**Shift 두 번**

![반월 Shift 두 번](half_ss.gif)

### 만월

**좌클릭**

![만월 좌클릭](full_l.gif)

**우클릭**

![만월 우클릭](full_r.gif)

**Shift+좌클릭**

![만월 Shift+좌클릭](full_sl.gif)

**Shift+우클릭**

![만월 Shift+우클릭](full_sr.gif)

**Shift 두 번**

![만월 Shift 두 번](full_ss.gif)

### 삭

**좌클릭**

![삭 좌클릭](new_l.gif)

**우클릭**

![삭 우클릭](new_r.gif)

**Shift+좌클릭**

![삭 Shift+좌클릭](new_sl.gif)

**Shift+우클릭**

![삭 Shift+우클릭](new_sr.gif)

**Shift 두 번**

![삭 Shift 두 번](new_ss.gif)

### 단월

**좌클릭**

![단월 좌클릭](dan_l.gif)

**우클릭**

![단월 우클릭](dan_r.gif)

**Shift+좌클릭**

![단월 Shift+좌클릭](dan_sl.gif)

**Shift+우클릭**

![단월 Shift+우클릭](dan_sr.gif)

**Shift 두 번**

![단월 Shift 두 번](dan_ss.gif)

[생성과 검증 방법](../../tools/README.md)
