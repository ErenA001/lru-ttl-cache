# LEARNING.md - LRU Önbellek ve TTL Üzerine Öğrenme Rehberi

## 1. Kavramlar

### Önbellek ve tahliye politikası
Önbellek, pahalı bir işlemin (disk, ağ, hesaplama) sonucunu hızlı erişilen küçük bir alanda tutar. Alan dolunca birini atmak gerekir; **LRU (Least Recently Used)** politikası "en uzun süredir kullanılmayanı at" der. Varsayım, yakın zamanda kullanılan verinin yakında yine kullanılacağıdır (zamansal yerellik).

### Neden hash map + çift bağlı liste?
LRU için iki iş de O(1) olmalı:

| İhtiyaç | Veri yapısı | Maliyet |
| --- | --- | --- |
| Anahtardan değere ulaşmak | `dict` | O(1) ortalama |
| "En yeni"yi öne almak, "en eski"yi atmak | Çift bağlı liste | O(1) |

Tek başına dict sıralamayı, tek başına liste aramayı O(n) yapar. Çözüm: dict, anahtarı doğrudan **liste düğümüne** işaret eder. Düğümün `prev`/`next` bağlantıları olduğu için dışarıdan arama yapmadan düğümü çıkarıp başa taşıyabiliriz. Tekli bağlı listede bir düğümü çıkarmak için öncekini bulmak gerekir (O(n)); bu yüzden çift bağlı liste şart.

### Sentinel (bekçi) düğümler
Listenin başında ve sonunda anahtarsız iki sahte düğüm vardır. Böylece gerçek bir düğümün `prev` ve `next` değeri **hiçbir zaman `None` olmaz**; "liste boş mu, ilk eleman mı, son eleman mı?" dallanmaları kaybolur. `remove` ve `push_front` her konumda aynı dört atamadır.

### Tembel (lazy) süre dolumu ve aktif temizlik
- **Tembel:** Süresi dolan kayıt, ona erişildiğinde silinir. Arka plan thread'i yok, ek maliyet yok; ama kimse dokunmazsa bellekte kalır.
- **Aktif:** Bir min-heap veya zamanlayıcı süresi dolanları arar; bellek daha temiz, karmaşıklık ve eşzamanlılık sorunları daha fazla.

Bu projede tembel yöntem seçildi, `purge_expired()` ise O(n) bir "elle süpür" aracıdır. Ödünleşim: `len(cache)` süresi dolmuş ama dokunulmamış kayıtları da sayar.

### Bağımlılık enjeksiyonu ile zaman
`clock` parametresi sayesinde testlerde `time.sleep` yok; `FakeClock.advance(5)` zamanı anında ilerletir. Testler hızlı ve kararlıdır (flaky değildir).

### Dekoratör ve memoization
`@cached` bir fonksiyonun argümanlarından **hashlenebilir anahtar** üretir (`make_key`), cache'e bakar, yoksa fonksiyonu çağırıp sonucu saklar. `None` sonucu da geçerli bir sonuçtur; bu yüzden "bulunamadı" için özel bir `_MISSING` nesnesi kullanılır.

### Referans modele karşı rastgele test
Karmaşık kodu, "açıkça doğru" ama yavaş/basit bir modelle karşılaştırırız. Burada model `OrderedDict` kullanır. Aynı rastgele işlemler ikisine de uygulanır; her adımda uzunluk ve anahtar sırası eşit olmalıdır. Elle yazılmamış sınır durumlarını da yakalar.

## 2. Mimari kararlar ve nedenleri

1. **`OrderedDict` kullanılmadı.** Amaç veri yapısını öğrenmek. `OrderedDict` testte *referans model* olarak kullanılır; kütüphanede yoktur.
2. **Düğüm aynı zamanda kayıttır.** `Node` hem anahtar/değer/`expires_at` taşır hem listenin bağlantısıdır. Eviction sırasında dict'ten silmek için `node.key` gerekir; bu yüzden anahtar düğümde saklanır.
3. **`UNSET` işaretçisi.** `put(..., ttl=None)` "asla dolmasın", ttl verilmemesi ise "varsayılanı kullan" demektir. İkisini ayırmak için `None` yetmez; küçük bir enum değeri kullanıldı.
4. **Süre dolumu `>=`.** Tam bitiş anı süresi dolmuş sayılır; sınır davranışı belirsiz kalmasın diye dokümante edildi ve test edildi.
5. **Okuma TTL'i uzatmaz.** Sliding expiration yerine mutlak bitiş zamanı; davranış daha öngörülebilir.
6. **`__contains__` ve `peek` yan etkisizdir** (recency/istatistik değişmez). `in` kontrolü LRU sırasını bozarsa hatalı tahliye olur. (`__contains__` yalnızca süresi dolmuş kaydı siler.)
7. **`__iter__` anlık görüntü üzerinde çalışır.** Döngü sırasında cache değişse bile liste bozulmaz.
8. **Doğrulama erken yapılır.** Geçersiz `ttl` ile `put` çağrısı, cache'i değiştirmeden hata verir.
9. **Thread-safe değil.** Kilit maliyeti ve karmaşıklığı temel tasarımı gölgelemesin diye stretch goal olarak bırakıldı.

## 3. Kodda nereye bakılmalı

- `lruttl/linked_list.py` -> `push_front`, `remove`, `move_to_front`: sentinel mantığı.
- `lruttl/cache.py` -> `get` (hit/miss/expire akışı), `put` (güncelleme ve tahliye), `_resolve_ttl` (`UNSET` kullanımı).
- `lruttl/decorator.py` -> `make_key` (kwargs sıralama, `typed`), `wrapper` (`_MISSING`).
- `tests/conftest.py` -> `FakeClock`.
- `tests/test_reference_model.py` -> `ReferenceModel` ve rastgele işlem döngüsü.
- `benchmarks/bench.py` -> Zipf iş yükü ve üç implementasyonun karşılaştırması.

## 4. Alıştırmalar

1. **(Kolay)** `LRUCache`'e `__bool__` yerine `is_full()` metodu ekle ve test yaz. `len(cache) == capacity` mi, yoksa süresi dolanları hesaba katmalı mı? Kararını belgele.
2. **(Kolay-Orta)** `ttl_remaining(key)` metodu ekle: kalan süreyi döndürsün, TTL yoksa `None`, anahtar yoksa/süresi dolmuşsa `KeyError`. Sınır anı testlerini `FakeClock` ile yaz.
3. **(Orta)** `on_evict(key, value)` geri çağrısı (callback) ekle. Hem LRU tahliyesinde hem süre dolumunda çağrılsın mı? Farklı nedenleri ayırt etmek için `reason` parametresi ekle.
4. **(Orta-Zor)** Min-heap tabanlı aktif expiry yaz: `(expires_at, key)` çiftlerini heap'te tut. Anahtar yeniden yazıldığında eski heap girdisi "bayat" kalır; bunu nasıl ele alırsın (lazy deletion)? Karmaşıklığı analiz et.
5. **(Zor)** `threading.RLock` ile thread-safe sürüm yaz ve birden fazla thread ile `put/get` yapan bir test yaz. Kilidi tüm metotlara mı koyarsın, yoksa `get`'teki "oku + yeniden sırala" bileşik işlemini mi korursun? `@cached` içinde aynı anahtar için fonksiyonun iki kez çalışmasını (cache stampede) nasıl önlersin?

## 5. Mülakat soruları

1. LRU cache'i neden `dict` + çift bağlı liste ile yaparız? Sadece `dict` ya da sadece liste kullansaydık karmaşıklık ne olurdu?
2. Tekli bağlı liste neden yetmez? Sentinel düğümler kodu nasıl sadeleştirir?
3. Tembel ve aktif süre dolumunun artıları/eksileri nelerdir? Hangi durumda hangisini seçerdin?
4. `time.sleep` kullanmadan TTL'li kodu nasıl test edersin? Bu tasarım hangi ilkeye dayanır?
5. `@cached` ile işaretlenmiş bir fonksiyon `None` döndürebiliyor veya argümanlarından biri liste ise ne olur? `f(1)` ile `f(1.0)` neden aynı anahtarı üretir ve `typed` bunu nasıl çözer?
