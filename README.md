# test1

MagicSpells 3.5 실험용 스펠 모음 (Spigot 1.12.2).

## 필요 플러그인
- MagicSpells 3.5
- EffectLib (1.12.2 지원 버전)

## 스펠
| 파일 | 설명 |
|---|---|
| `MagicSpells/spells-holdaura.yml` | 다이아몬드 검을 들고 있으면 발밑에 화염 원 파티클 |

## 적용 방법
1. `MagicSpells/` 안의 `spells-*.yml` 파일을 서버의 `plugins/MagicSpells/` 에 복사
2. `/c reload`
3. `/c teach <플레이어> holdaura`

## 문제 해결
- 들고 있지 않아도 파티클이 나오면: `holdaura`의 `modifiers`를 `holdaura-fx` 쪽으로 옮기세요.
- 파티클이 안 나오면: EffectLib 설치 여부와 `particle` 이름(`flame` / `FLAME`)을 확인하세요.
