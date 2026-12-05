# RELEASE-NOTES.md

## neurocad 1.0.43

Release date: 2026-12-05

---

### English

- **Fixed the admin account being created with an empty password on every fresh install.** `SUPERADMIN_PASSWORD` defaulted to `""` while `TEST_PASSWORD` defaulted to `"test"`. On the very first start there is no `.env` on disk yet — `ensure_workdirs()` writes it later — so the admin was created with the hash of an empty string, and the login form cannot submit an empty password. The account was unusable, and on subsequent starts `ensure_user` only logged «уже существует» without repairing it. The default is now `"admin"`, and `ensure_user` heals a bootstrap account that still carries the empty-password hash. A password the operator changed by hand is never overwritten.
- **The signup form now explains why «Зарегистрироваться» is greyed out.** A login shorter than 8 characters used to hide the hint line under the field, so the user was left with a disabled button and no explanation. Typing a non-empty short login — or leaving the field — now shows «Логин должен быть не короче 8 символов».

### Русский

- **Исправлено создание админа с пустым паролем на каждой чистой установке.** `SUPERADMIN_PASSWORD` по умолчанию был пустой строкой, тогда как у `TEST_PASSWORD` дефолт был `"test"`. При самом первом запуске `.env` на диске ещё нет — его создаёт `ensure_workdirs()` позже — поэтому админ создавался с хешем пустой строки, а форма входа не принимает пустой пароль. Аккаунт был непригоден, а при следующих запусках `ensure_user` лишь писал «уже существует» и не чинил его. Теперь дефолт — `"admin"`, а `ensure_user` сам лечит bootstrap-аккаунт, у которого остался хеш пустого пароля. Пароль, который оператор сменил вручную, не перезаписывается.
- **Форма регистрации теперь объясняет, почему кнопка «Зарегистрироваться» серая.** При логине короче 8 символов строка-подсказка под полем скрывалась, и пользователь оставался с неактивной кнопкой и без объяснений. Теперь при вводе непустого короткого логина (и при потере фокуса) показывается «Логин должен быть не короче 8 символов».
