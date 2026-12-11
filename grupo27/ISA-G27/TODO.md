### LISTA DE TODO (DE ULTRA BAJA PRIORIDAD -hacer solo si sobra tiempo y tokens-)

- [ ] ***(Dificultad: 1)*** Cambiar el modo en que funciona RTI y TRAP para que sea mas desacoplado, ya que esta implementado para que se maneje desde el simulador a través de una llamada a un método, pero se tendría que poner el comportamiento en la propia instrucción y no en el simulador.

- [ ] ***(Dificultad: 1)*** Cambiar el modo de retorno desde llamadas al sistema *TRAP* para que no utilice R7 como si fuese una subrutina. En lugar de eso se podría guardar en la pila un dato extra que sea el PC de retorno.

- [ ] ***(Dificultad: 2)*** Rehacer el sistema operativo, pero en vez de tener dos instrucciones especializadas del propio simulador, implementar interrupciones, tabla de interrupciones, controladores de interrupciones, memoria mapeada de dispositivos (KBSR, KBDR, DSR, DDR) (MCR tendrá de bit 15 al *clock enable*, que se pone en 0 al llamar a HALT, y de bit 14 tendrá a *wait for interrupt*, que detendrá el reloj hasta que ocurra una interrupción como cuando se pulsa una tecla, de esta forma GETC no necesitara hacer *bussy waiting*, sino que simplemente esperara la interrupción)

- [ ] ***(Dificultad: 4)*** Implementar un modulo aparte que se pueda aprovechar usando *Ducktyping* que sea *debugger*, que se pueda utilizar desde dentro del simulador para ir paso a paso, inspeccionar un rango de instrucciones, inspeccionar registros, inspeccionar memoria, inspeccionar *breakpoints*, cambiar valores durante la ejecución, pausar, continuar, paso siguiente, paso ingresante, etc.

- [ ] ***(Dificultad: 1)*** Implementar predictores de salto de *forward never taken* (nunca delante, siempre atrás), *forward always taken* (siempre adelante, nunca atrás), *buffered 1 bit* (con historial, 1 bit) y *buffered 2 bits* (con historial, 2 bits).

- [ ] ***(Dificultad: 4)*** Aplicación con GUI para trabajar con una interfaz y no desde la consola.

- [ ] ***(Dificultad: 3)*** Ver de agregar la capacidad de cambiar comportamiento que tambien esta definido por la ISA pero no en las instrucciones, como por ejemplo, cantidad de registros (y formato de estos), cantidad de espacios de memoria (formato, tamaño y cantidad de estas), registros auxiliares (pc, condiciones, PSR, etc. ya sea mapeados en la propia memoria o como registros aparte). De esta manera el simulador podría ser un modulo que se adapte a cualquier ISA, e inclusive poderse elegir que ISA utilizar al ejecutar.

- [ ] ***(Dificultad: 5)*** Revisar las instrucciones para ver de agregar DIVF *Division fraction* que devuelva parte fraccionaria de la division, en vez de MOD o de OR, ya que estas se usan muy ocasionalmente. Esto solucionaría todo los problemas de división en formato Q de 16 bits (Se tendría que cambiar la ISA-G27 y rehacer el *benchmark*).

- [ ] ***(Dificultad: 5)*** Revisar las instrucciones de Memoria, ya que es posible que se pueda plantear de una mejor manera (en especial LDIB STIB que usan BPCoffset8 cuando no haría falta) (Se tendería que cambiar la ISA-G27 y rehacer el *benchmark*).

- [ ] ***(Dificultad: 5)*** Revisar las instrucciones de Bitshift, ya que es posible eliminar las de overflow por que se puede conseguir fácilmente el mismo efecto al hacer bitshift al lado contrario con el complemento. (Se tendería que cambiar la ISA-G27 y rehacer el *benchmark*).