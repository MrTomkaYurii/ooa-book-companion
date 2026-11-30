workspace "Платформа доставки" {
    model {
        client = person "Клієнт"
        seller = person "Продавець"
        courier = person "Курʼєр"
        support = person "Оператор підтримки"
        psp = softwareSystem "Платіжний провайдер" "" "External"
        maps = softwareSystem "Картографічний сервіс" "" "External"
        notify = softwareSystem "Сервіс сповіщень" "" "External"
        platform = softwareSystem "Платформа доставки" {
            clientApp = container "Застосунок клієнта" "" "мобільний застосунок"
            sellerApp = container "Кабінет продавця" "" "вебзастосунок"
            courierApp = container "Застосунок курʼєра" "" "мобільний застосунок"
            gateway = container "API-шлюз" "" "шлюз"
            orders = container "Сервіс «Замовлення»" "" "Python" {
                controller = component "КонтролерОформлення" "" "клас «control»"
                machine = component "АвтоматЗамовлення" "" "автомат станів"
                repo = component "РепозиторійЗамовлень" "" "клас «repository»"
                catalogClient = component "КлієнтКаталогу" "" "адаптер"
                paymentEvents = component "ОбробникПодійОплати" "" "підписник"
            }
            catalog = container "Сервіс «Каталог»" "" "Python"
            payments = container "Сервіс «Платежі»" "" "Python"
            delivery = container "Сервіс «Доставка»" "" "Python"
            customers = container "Сервіс «Клієнти»" "" "Python"
            broker = container "Брокер подій" "" "брокер повідомлень"
            db = container "Бази даних сервісів" "" "реляційна СКБД"
        }
        gateway -> controller "оформити_замовлення, скасувати" "HTTP"
        controller -> catalogClient "Перевіряє ціни"
        catalogClient -> catalog "Ціни й наявність" "HTTP"
        controller -> machine "Подія оформити"
        controller -> repo "Зберігає замовлення"
        controller -> payments "Ініціює оплату" "HTTP"
        broker -> paymentEvents "ЗамовленняОплачено"
        paymentEvents -> machine "Сигнал платіжПідтверджено"
        machine -> repo "Зберігає стан"
        repo -> db "Читає й пише" "SQL"
        client -> clientApp "Використовує"
        seller -> sellerApp "Використовує"
        courier -> courierApp "Використовує"
        clientApp -> gateway "Запити" "HTTPS/JSON"
        sellerApp -> gateway "Запити" "HTTPS/JSON"
        courierApp -> gateway "Запити" "HTTPS/JSON"
        gateway -> catalog "Пошук товарів" "HTTP"
        gateway -> customers "Профілі" "HTTP"
        gateway -> delivery "Призначення" "HTTP"
        payments -> psp "Платежі й повернення" "HTTPS"
        payments -> broker "Публікує ПлатіжПідтверджено"
        orders -> broker "Публікує ЗамовленняОплачено"
        delivery -> broker "Публікує ДоставкуЗавершено"
        broker -> delivery "Доставляє ЗамовленняОплачено"
        support -> platform "Переглядає й скасовує замовлення"
        psp -> platform "Підтверджує оплату" "вебхук"
        platform -> maps "Будує маршрути" "HTTPS"
        platform -> notify "Надсилає сповіщення" "HTTPS"
    }
    views {
        systemContext platform "Context" {
            include *
            autolayout lr
        }
        container platform "Containers" {
            include *
            autolayout tb
        }
        component orders "OrdersComponents" {
            include *
            autolayout lr
        }
    }
}
