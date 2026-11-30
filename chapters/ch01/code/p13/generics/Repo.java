// Підрозділ 1.3. Параметричний поліморфізм у Java: обмежений параметр типу; стирання типів.
import java.util.*;

interface МаєІдентифікатор { String ід(); }

record Курʼєр(String ід, String імʼя) implements МаєІдентифікатор {}
record Продавець(String ід, String назва) implements МаєІдентифікатор {}

final class Репозиторій<T extends МаєІдентифікатор> {      // шаблон з обмеженням T
    private final Map<String, T> записи = new LinkedHashMap<>();
    void зберегти(T обʼєкт) { записи.put(обʼєкт.ід(), обʼєкт); }
    Optional<T> знайти(String ід) { return Optional.ofNullable(записи.get(ід)); }
    int кількість() { return записи.size(); }
}

public class Repo {
    public static void main(String[] args) {
        var курʼєри = new Репозиторій<Курʼєр>();               // звʼязування T := Курʼєр
        курʼєри.зберегти(new Курʼєр("k-1", "Олена"));
        // курʼєри.зберегти(new Продавець("p-1", "Вареничка"));  // помилка компіляції
        var продавці = new Репозиторій<Продавець>();
        продавці.зберегти(new Продавець("p-1", "Вареничка"));
        System.out.println(курʼєри.знайти("k-1").map(Курʼєр::імʼя).orElse("—"));
        System.out.println("Один клас під час виконання: " + (курʼєри.getClass() == продавці.getClass()));
    }
}
