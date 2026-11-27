# Compatibilidad

| Blender | Estado | Notas |
| --- | --- | --- |
| 4.2 LTS | soportado | sin `media_type`; EEVEE = `BLENDER_EEVEE_NEXT`. No probado en esta release |
| 4.5 LTS | soportado | igual que 4.2. No probado en esta release |
| 5.2 LTS | probado | `selfcheck.sh` completo en 5.2.2, Windows 11, CPU |

El skeleton y el renderer nunca asumen un nombre de pase o de enum: prueban, saltean y loguean.
Si una build nueva rompe algo, corré `selfcheck.sh` y abrí un issue con el log.
