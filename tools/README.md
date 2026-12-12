# tools

MagicSpells 3.5 + EffectLib 이펙트를 만들고 미리 보는 보조 스크립트입니다. Python 3 와 `pyyaml`, `Pillow` 가 필요합니다.

```
pip install pyyaml pillow
```

## gen_grandiflora.py — 그란디플로라 스킬 이펙트 생성

`MagicSpells/spells-grandiflora.yml` 의 스킬 부분(꽃잎 베기, 만개, 난화, 낙화)을 수식으로 다시 만들어 덮어씁니다.
파일 앞부분(아이템, 변수, 입력 처리, 오라)과 꽃잎 장막, 피해 스펠은 파일에 있는 그대로 유지합니다.

```
python3 tools/gen_grandiflora.py MagicSpells/spells-grandiflora.yml
```

다른 무기를 만들 때 쓸 수 있는 부품 함수:

| 함수 | 만드는 것 |
|---|---|
| `two_tone_rose(...)` | 입체 다알리아 한 송이 (꽃심 + 꽃잎 3층, `sky=` 로 거꾸로 매달기, `palette=` 로 색) |
| `petal_burst(...)` | 빙글빙글 돌며 퍼져 날아가는 꽃잎 |
| `petal_rain(...)` | 하늘에서 쏟아지는 꽃잎 / 반짝임 |
| `swing(...)` | 한 번의 휘두르기 궤적 (방향, 기울기, 반경) |
| `petal_swing(...)` | 꽃잎 모양을 그리는 베기 궤적 |
| `ring(...)`, `sphere(...)`, `sound(...)` | 고리, 구, 효과음 |

좌표는 EffectLib `orient: true` 기준 **x = 앞, y = 위, z = 옆(+z 오른쪽)** 입니다.

## gen_dualblade.py — 쌍검 생성

`MagicSpells/spells-dualblade.yml` 전체를 만듭니다. 칼날 색(`RIGHT`, `LEFT`), 아이템 이름·재료, 5타 후 잠금 시간(`LOCK_TICKS`), 타 사이 최소 간격(`GAP`)은 스크립트 맨 위에서 바꿉니다.

```
python3 tools/gen_dualblade.py MagicSpells/spells-dualblade.yml
```

`tools/archive/gen_dualblade_path.py` 는 이전 버전(칼끝이 끊기지 않는 하나의 궤적 + 정면 강약)을 보관한 것입니다. 같은 명령으로 실행하면 그 버전으로 되돌릴 수 있습니다.

## gen_crossblade.py — 십자검 생성

`MagicSpells/spells-crossblade.yml` 전체를 만듭니다. 색(`PALETTE`), 이름·재료, 잠금 시간(`LOCK_TICKS`), 타 사이 최소 간격(`GAP`), 칼 길이(`R`)는 스크립트 맨 위에서 바꿉니다.
각 베기는 `Cut(면, 시작 각도, 끝 각도, 틱)` 한 줄로 정의되어 있어 베는 방향을 쉽게 바꿀 수 있습니다.

```
python3 tools/gen_crossblade.py MagicSpells/spells-crossblade.yml
```

## gen_moonblade.py / moonfx.py — 단월검 생성

`MagicSpells/spells-moonblade.yml` 전체를 만듭니다. 이펙트 부품(초승달 검기, 반달 베기, 나선 비행, 달 아이콘 등)은 `moonfx.py` 에 있습니다.
위상은 하나씩 추가하며, `BUILT` 에 없는 위상의 입력은 액션바에 '준비 중'을 띄웁니다. 쿨타임은 `CD`(0.25초 단위)에서 바꿉니다.

```
python3 tools/gen_moonblade.py MagicSpells/spells-moonblade.yml
python3 tools/verify_moonblade.py  # PyYAML 필요
```

## animate.py — GIF 미리보기

스펠 파일의 이펙트를 틱 단위(지연, 반복 횟수, 반복 간격)로 재생해 3인칭 시점 GIF 로 저장합니다.
파티클이 남아 있는 시간은 1.12 기준 근삿값이고, 크기·밝기는 대략적인 표현입니다.

```
python3 tools/animate.py MagicSpells/spells-grandiflora.yml out.gif <스킬>
```

`<스킬>`: 그란디플로라 `slash`, `bloom`, `flurry`, `veil`, `petalfall`, `aura` / 쌍검 `dual_combo` / 십자검 `cross_combo` (파일 인자도 해당 무기 파일로)
(새 스킬은 파일 아래쪽 `SKILLS` 에 스펠 이름과 시작 틱, 카메라 위치를 추가)

`render(...)` 는 타임라인 항목에 네 번째 값으로 시전자 방향(yaw, 도)을 받고, `player_path`(틱 → 플레이어 위치)와
`targets`(대상 위치, 빨간 윤곽)로 이동과 대상을 함께 그릴 수 있습니다.

## preview_moonblade.py — 단월검 GIF 전체 렌더링

단월검의 모든 입력(위상 전환, 개기월식, 단월 및 네 위상 × 좌클릭·우클릭·쉬프트+좌·쉬프트+우·쉬프트 두 번)을 `previews/moonblade/` 에 GIF 로 만듭니다.
결과는 `previews/moonblade/README.md` 에서 한눈에 볼 수 있습니다.

```
python3 tools/preview_moonblade.py                      # 전부
python3 tools/preview_moonblade.py MagicSpells/spells-moonblade.yml previews/moonblade full_l new_r   # 일부만
```
