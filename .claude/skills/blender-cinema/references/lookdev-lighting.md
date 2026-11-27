# Lookdev e iluminación

## PBR

Albedo medido, nunca gris de librería. Roughness con variación, no constante. IOR correcto por
material (agua 1.33, vidrio 1.5, piel 1.4, metal por conductividad). Normal sutil: si se ve el
relieve a tamaño de entrega, está exagerado.

## Luz

Tres puntos mínimo: key motivada, fill por bounce o área, rim de separación. La key define la
dirección; el fill nunca la contradice. Prácticas visibles existen como geometría con emisión real.

## HDRI

Una sola por set. Rotación ajustada para que el sol coincida con la key. Strength 0.3–1.0; si
tenés que subirla para ver algo, el problema son las luces, no el HDRI.

## Control de calidad

Pasada de falso color: nada clipeado sobre el sujeto. Histograma sin columna en el extremo.
Sombras con detalle, no negro plano. Espejos con algo que reflejar.

## Errores

HDRI de mediodía para escena nocturna, rim más fuerte que la key, emisión sin geometría, DOF a
f/1.4 sobre un plano general.
