!create pr1 : Prodavets
!create t2 : Tovar
!set t2.tsina := Hroshi(45, 'UAH')
!insert (pr1, t2) into Proponuie
!create z1 : Zamovlennia
!create p1 : PozytsiiaZamovlennia
!set p1.kilkist := 2
!set p1.tsina := Hroshi(45, 'UAH')
!insert (z1, p1) into Sklad
!insert (p1, t2) into Stosuietsia
!insert (z1, pr1) into Rozmishchene
!create z2 : Zamovlennia
? Hroshi(45, 'UAH') = Hroshi(45, 'UAH')
? p1.tsina = t2.tsina
? Hroshi(45, 'UAH') = Hroshi(45, 'EUR')
? z1.dostavka.kurier = null
? z1.dostavka.kurier <> null
? z1.dostavka
? z1.pozytsiyi.kilkist->asSet()->sum()
? z1.suma = 1

quit
