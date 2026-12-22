# ttydoctor

**¿Tu ESP32, Arduino o adaptador USB-RS485 no aparece en Linux? Ejecuta un comando y descubre por qué.**

[English](README.md)

![ttydoctor explica que brltty tomó una placa CH340 y muestra los comandos para arreglarlo](docs/demo.svg)

ttydoctor revisa tu computadora, explica la causa y te da los comandos exactos para arreglarla. Por ahora sus mensajes están en inglés.

- **Solo lee.** Muestra la solución y tú decides si la ejecutas.
- **Nunca abre el puerto**, así que no reinicia tu placa.
- **Sin dependencias.** Solo necesita Python 3.9 o más nuevo.

## Instalar

```bash
pipx install git+https://github.com/mauchisal-create/ttydoctor
```

## Usar

```bash
ttydoctor          # revisa todo lo que está conectado
ttydoctor watch    # diagnostica las placas al conectarlas
sudo ttydoctor     # también ve programas de otros usuarios
```

## Qué detecta

| Síntoma | Causa |
|---|---|
| El puerto desaparece al conectar la placa | `brltty` (soporte para pantallas braille) tomó el chip USB |
| `Permission denied` | No estás en el grupo del puerto (`dialout`, `uucp`...) |
| Sigue el error después de `usermod` | Falta cerrar sesión y volver a entrar |
| `Device or resource busy` | Otro programa tiene abierto el puerto, y te dice cuál |
| Nada funciona después de actualizar | Cambió el kernel y falta reiniciar |
| Sale en `lsusb`, pero no hay puerto | Falta el driver, está bloqueado o no se cargó |
| No sale en `lsusb` | Cable de solo carga, puerto USB o hub dañado |
| Se conecta y desconecta sin parar | Cable, alimentación o firmware que falla (`watch`) |
| La carga falla a veces | ModemManager puede estar consultando la placa |
| No se ve en Docker o WSL | Falta compartir el dispositivo USB |

## Estado

Es la versión 0.1. Se probó con un ESP32 en una computadora real con Linux Mint 22.3, con el puerto libre y ocupado. Las demás fallas solo se han probado con sistemas simulados y **falta probarlas en placas y distribuciones reales**. Si se equivoca, [abre un issue](https://github.com/mauchisal-create/ttydoctor/issues) con la salida de `ttydoctor --snapshot`, que no incluye nombres de usuario ni números de serie.

Licencia [MIT](LICENSE).
