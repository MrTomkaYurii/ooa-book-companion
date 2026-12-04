import java.math.BigDecimal;
import java.math.RoundingMode;

class Замовлення {
    private String номер;
    private СтатусЗамовлення статус;
    private java.util.List<Позиція> позиції;

    public Замовлення(String номер) {
        this.номер = номер;
        this.статус = СтатусЗамовлення.ЧЕРНЕТКА;
        this.позиції = new java.util.ArrayList<>();
    }

    public void додати(Позиція п) {
        if (статус == СтатусЗамовлення.ОФОРМЛЕНО) {
            throw new IllegalStateException("Неможливо додати позицію до оформленого замовлення");
        }
        позиції.add(п);
    }

    public void оформленити() {
        if (статус == СтатусЗамовлення.ОФОРМЛЕНО) {
            throw new IllegalStateException("Замовлення вже оформлено");
        }
        статус = СтатусЗамовлення.ОФОРМЛЕНО;
    }

    public Гроші сума() {
        return позиції.stream()
                .map(Позиція::сума)
                .reduce(Гроші.нуль(), Гроші::плюс);
    }

    public Гроші до_сплати(ПравилоЗнижки пр) {
        return пр.знижка(сума());
    }

    public String toString() {
        return "Замовлення №" + номер + ", Статус: " + статус;
    }

    public java.util.List<Позиція> getПозиції() {
        return позиції;
    }

    public СтатусЗамовлення getСтатус() {
        return статус;
    }

    public String getНомер() {
        return номер;
    }
}

class Позиція {
    private String назва;
    private Гроші ціна;
    private int кількість;

    public Позиція(String назва, Гроші ціна, int кількість) {
        this.назва = назва;
        this.ціна = ціна;
        this.кількість = кількість;
    }

    public Гроші сума() {
        return ціна.помножити(кількість);
    }

    public String toString() {
        return назва + " (" + кількість + " × " + ціна + ")";
    }
}

interface ПравилоЗнижки {
    Гроші знижка(Гроші сума);
}

class ЗнижкаВідСуми implements ПравилоЗнижки {
    private Гроші поріг;
    private int відсотки;

    public ЗнижкаВідСуми(Гроші поріг, int відсотки) {
        this.поріг = поріг;
        this.відсотки = відсотки;
    }

    public Гроші знижка(Гроші сума) {
        if (сума.більше(поріг)) {
            return сума.частка(відсотки);
        }
        return Гроші.нуль();
    }
}

class БезЗнижки implements ПравилоЗнижки {
    public Гроші знижка(Гроші сума) {
        return Гроші.нуль();
    }
}

class Гроші {
    private static final String ВАЛЮТА = "UAH";
    private int копійки;

    public Гроші(int копійки) {
        this.копійки = копійки;
    }

    public static Гроші нуль() {
        return new Гроші(0);
    }

    public static Гроші з(BigDecimal value) {
        return new Гроші(value.multiply(BigDecimal.valueOf(100)).intValue());
    }

    public BigDecimal доBigDecimal() {
        return new BigDecimal(копійки).divide(BigDecimal.valueOf(100), 2, RoundingMode.HALF_UP);
    }

    public Гроші плюс(Гроші інші) {
        return new Гроші(копійки + інші.копійки);
    }

    public Гроші мінус(Гроші інші) {
        return new Гроші(копійки - інші.копійки);
    }

    public Гроші помножити(int n) {
        return new Гроші(копійки * n);
    }

    public Гроші частка(int відсотки) {
        return new Гроші((int) (kopійки * відсотки / 100.0));
    }

    public boolean більше(Гроші інші) {
        return копійки > інші.копійки;
    }

    public boolean equals(Object o) {
        if (this == o) return true;
        if (o == null || getClass() != o.getClass()) return false;
        Гроші гроші = (Гроші) o;
        return копійки == гроші.копійки;
    }

    public int hashCode() {
        return копійки;
    }

    public String toString() {
        return доBigDecimal().setScale(2, RoundingMode.HALF_UP).toString() + " " + ВАЛЮТА;
    }
}

enum СтатусЗамовлення {
    ЧЕРНЕТКА, ОФОРМЛЕНО, ОПЛАЧЕНО
}

abstract class Оплата {
    public abstract String опис();
    public abstract boolean можна_повернути();
}

class Картка extends Оплата {
    private String маска;

    public Картка(String маска) {
        this.маска = маска;
    }

    public String опис() {
        return "Картка: " + маска;
    }

    public boolean можна_повернути() {
        return true;
    }
}

class Готівка extends Оплата {
    public String опис() {
        return "Готівка";
    }

    public boolean можна_повернути() {
        return false;
    }
}

class Бонуси extends Оплата {
    private int кількість;

    public Бонуси(int кількість) {
        this.кількість = кількість;
    }

    public String опис() {
        return "Бонуси: " + кількість + " балів";
    }

    public boolean можна_повернути() {
        return true;
    }
}

public class Main {
    public static void main(String[] args) {
        Замовлення замовлення = new Замовлення("1024");
        замовлення.додати(new Позиція("Борщ", Гроші.з(new BigDecimal("150.00")), 2));
        замовлення.додати(new Позиція("Пампушки", Гроші.з(new BigDecimal("85.00")), 1));
        замовлення.оформити();

        System.out.println("Сума замовлення: " + замовлення.сума());
        ПравилоЗнижки знижка10 = new ЗнижкаВідСуми(Гроші.з(new BigDecimal("300.00")), 10);
        System.out.println("Сума до сплати зі знижкою 10% від 300.00: " + замовлення.до_сплати(знижка10));
        System.out.println("Сума до сплати без знижки: " + замовлення.до_сплати(new БезЗнижки()));

        try {
            замовлення.додати(new Позиція("Компот", Гроші.з(new BigDecimal("50.00")), 1));
        } catch (IllegalStateException e) {
            System.out.println("Помилка: " + e.getMessage());
        }

        Оплата картка = new Картка("****4242");
        Оплата готівка = new Готівка();
        Оплата бонуси = new Бонуси(500);

        System.out.println("Опис оплати:");
        System.out.println(опис(картка));
        System.out.println(опис(готівка));
        System.out.println(опис(бонуси));

        System.out.println("Можна повернути:");
        System.out.println(можна_повернути(картка) ? "Картка: так" : "Картка: ні");
        System.out.println(можна_повернути(готівка) ? "Готівка: так" : "Готівка: ні");
        System.out.println(можна_повернути(бонуси) ? "Бонуси: так" : "Бонуси: ні");

        Гроші гроші1 = new Гроші(100);
        Гроші гроші2 = new Гроші(100);
        System.out.println("Гроші(100) == Гроші(100): " + (гроші1.equals(гроші2) ? "так" : "ні"));
    }

    public static String опис(Оплата оплата) {
        if (oplата instanceof Картка) {
            return "Картка: " + ((Картка) оплата).маска;
        } else if (oplата instanceof Готівка) {
            return "Готівка";
        } else if (oplата instanceof Бонуси) {
            return "Бонуси: " + ((Бонуси) оплата).кількість + " балів";
        } else {
            return "Невідомий тип оплати";
        }
    }

    public static boolean можна_повернути(Оплата оплата) {
        if (oplата instanceof Картка) {
            return true;
        } else if (oplата instanceof Готівка) {
            return false;
        } else if (oplата instanceof Бонуси) {
            return true;
        } else {
            return false;
        }
    }
}
