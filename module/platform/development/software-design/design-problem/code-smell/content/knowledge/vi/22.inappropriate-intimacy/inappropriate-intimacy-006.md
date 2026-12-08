# Đánh giá kết hợp đối tượng thay cho quan hệ kế thừa gây lộ chi tiết

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện **Inappropriate Intimacy** (phụ thuộc quá sâu vào chi tiết nội bộ) giữa lớp con và lớp cha, đặc biệt khi lớp con truy cập hoặc sửa các trường `protected`, phụ thuộc thứ tự gọi hàm nền hoặc dựa vào các bất biến không được công bố.
- Phân biệt **kế thừa để thể hiện quan hệ “là một” (is-a)** với **kế thừa chỉ để tái sử dụng mã**; đánh giá sự thay thế được (*substitutability*) theo hợp đồng, không chỉ theo cú pháp `extends`.
- Phác thảo thiết kế **kết hợp đối tượng (composition) và ủy quyền (delegation)**: đối tượng sử dụng một cộng tác viên qua hợp đồng rõ ràng, thay vì thừa hưởng trạng thái và phương thức triển khai của lớp khác.
- Xác định điều gì nên thuộc **entity/value object**, điều gì thuộc **policy**, và điều gì là nhiệm vụ **điều phối** của service.
- Kiểm chứng thay đổi bằng **test, dữ liệu biên, lịch sử thay đổi, cấu hình runtime, public API và chỉ số phụ thuộc**, tránh refactoring máy móc gây lỗi hành vi.
- Biết khi nào nên **giữ kế thừa** vì hợp đồng phân loại, framework hoặc điểm mở rộng đã được xác nhận; khi nào composition chỉ thêm một tầng không cần thiết.

## 1. Bản chất của Inappropriate Intimacy trong quan hệ kế thừa

Một lớp có thể trở nên phụ thuộc quá sâu vào một lớp khác khi nó biết và thao tác nhiều **chi tiết triển khai** mà lẽ ra lớp kia phải tự bảo vệ. Với kế thừa, điều này thường xảy ra khi lớp con dùng các trường hoặc helper `protected` của lớp cha như một phần của cách tính riêng.

Ví dụ:

```java
class BaseShippingCalculator {
    protected long baseFeeVnd;
    protected long feePerKgVnd;
}

class ExpressShippingCalculator extends BaseShippingCalculator {
    ExpressShippingCalculator() {
        baseFeeVnd = 40_000L;
        feePerKgVnd = 13_000L;
    }
}
```

Lớp con đang biết **hai trường cụ thể** của lớp cha và cách chúng tham gia phép tính. Nếu lớp cha thay cách lưu giá, gom hai trường thành một kiểu bất biến hoặc thêm một điều kiện mới, lớp con có thể phải sửa theo hoặc bị sai hành vi.

Đây là biểu hiện của **Inappropriate Intimacy**: việc tái sử dụng mã gắn lớp con vào **cấu trúc bên trong**, thay vì một hợp đồng ổn định.

> Câu hỏi quan trọng không phải “Có dùng `extends` không?” mà là **“Lớp con cần biết bao nhiêu về việc lớp cha *làm thế nào*, thay vì lớp cha *cam kết điều gì*?”**

Không phải mọi `protected` hoặc `override` đều là smell. Một framework có thể chủ đích cung cấp các hook ổn định cho lớp con mở rộng. Điều cần điều tra là **phạm vi hiểu biết nội bộ, mức độ lệ thuộc và hậu quả khi một phía thay đổi**.

## 2. Kế thừa và kết hợp đối tượng khác nhau ở đâu?

### 2.1. Kế thừa: lớp con là một kiểu chuyên biệt của lớp cha

Trong Java:

```java
class Child extends Parent {
    // Có thể override các phương thức cho phép.
}
```

Lớp con nhận quan hệ kiểu với `Parent` và có thể thừa hưởng hành vi. Điều này phù hợp nhất khi:

- Lớp con thật sự đáp ứng **hợp đồng của kiểu cha**.
- Caller dùng `Parent` vẫn có thể dùng `Child` mà không bị phá giả định hợp đồng.
- Các điểm mở rộng được thiết kế rõ và ổn định.
- Việc thay đổi lớp cha có phạm vi ảnh hưởng có thể hiểu và kiểm soát.

Kế thừa không chỉ là “cách gọi lại hàm mà không copy code”. Nó tạo ra **cam kết về kiểu và sự thay thế**.

### 2.2. Composition: một đối tượng có và sử dụng đối tượng khác

```java
final class DeliveryQuoteService {
    private final ShippingFeePolicy policy;

    DeliveryQuoteService(ShippingFeePolicy policy) {
        this.policy = policy;
    }

    long feeVnd(ShippingBatch batch) {
        return policy.feeVnd(batch);
    }
}
```

Ở đây `DeliveryQuoteService` **có một dependency** là `ShippingFeePolicy`; nó không phải một subtype của policy. Service chỉ cần biết **phương thức được cam kết**, không được thừa hưởng các field, constructor, helper và vòng đời triển khai của policy.

Các lợi ích có thể có:

- Thay implementation của policy mà không sửa mã điều phối.
- Cô lập quy tắc phí khỏi một danh sách `protected` field.
- Có thể test policy riêng và test phối hợp riêng.
- Chọn implementation ở nơi lắp ráp phụ thuộc (*composition root*).
- Hạn chế ràng buộc giữa vòng đời service và trạng thái nội bộ của policy.

Nhưng composition cũng có chi phí: thêm đối tượng, dependency injection, khả năng điều hướng qua nhiều lớp và đôi khi một tầng forwarding không cần thiết. **Không phải thay mọi `extends` bằng interface + factory + registry.**

### 2.3. So sánh ngắn

| Tiêu chí | Kế thừa | Composition |
| --- | --- | --- |
| Quan hệ chính | **is-a**: lớp con là subtype | **has-a/uses-a**: một đối tượng sử dụng cộng tác viên |
| Tái sử dụng | Thừa hưởng/override triển khai | Gọi qua phương thức hoặc hợp đồng của đối tượng khác |
| Phụ thuộc vào cấu trúc nội bộ | Có thể tăng nếu dùng `protected` field/hook | Có thể giảm nếu giao diện hẹp và đóng gói tốt |
| Thay biến thể lúc chạy | Thường quyết định bởi kiểu instance | Có thể chọn hoặc cung cấp policy theo vòng đời |
| Hợp đồng thay thế | Bắt buộc cân nhắc theo kiểu cha | Cân nhắc theo hợp đồng của dependency |
| Chi phí | Có thể tạo hierarchy khó thay đổi | Có thể thêm nhiều collaborator/forwarder |
| Khi phù hợp | Hệ phân loại thực, framework extension ổn định | Các chính sách, thuật toán hoặc phụ thuộc thay đổi độc lập |

**Composition và polymorphism không đối lập tuyệt đối**: một interface với nhiều implementation có thể được sử dụng *bằng composition* trong service.

## 3. Những dấu hiệu lớp con đang biết quá nhiều

Hãy đọc cả lớp cha, lớp con và caller. Một số tín hiệu thường gặp:

### 3.1. Lớp con sửa nhiều trường `protected`

```java
class ExpressCalculator extends StandardCalculator {
    ExpressCalculator() {
        this.baseFeeVnd = 40_000L;
        this.perKgVnd = 13_000L;
        this.roundingMode = 1;
    }
}
```

Lớp con phải hiểu từng trường biểu thị gì, các trường có liên quan với nhau không và khi nào cần gán. Nếu lớp cha thêm bất biến “mức phí mỗi kg không được âm”, lớp con có thể bỏ qua bất biến đó bằng việc gán field trực tiếp.

Tuy nhiên, một field `protected` là dấu hiệu **cần xem xét**, không tự động là lỗi. Cần kiểm tra hợp đồng mở rộng của lớp cha.

### 3.2. Override phụ thuộc thứ tự gọi hàm `super`

```java
@Override
long calculate() {
    super.prepareWeight();
    long weight = cachedWeightGrams;
    return calculateExpressFee(weight);
}
```

Đây là **mã phác thảo**. Lớp con phải biết `prepareWeight()` ghi vào `cachedWeightGrams` trước khi có thể tính phí. Nếu lớp cha thay cơ chế cache hoặc khi nào tính lại trọng lượng, lớp con có thể đọc dữ liệu cũ.

Một hook có hợp đồng rõ như `protected calculateFee(BillableWeight weight)` có thể tốt hơn việc dựa vào side effect của helper.

### 3.3. Override gần như toàn bộ thuật toán

Nếu lớp con phải ghi đè phần lớn phương thức của lớp cha để tránh logic không phù hợp, quan hệ kế thừa có thể đang được dùng **chỉ để tái sử dụng một vài dòng**. Khi đó nên xem xét trích phần chung thành collaborator.

### 3.4. Lớp cha đổi làm nhiều lớp con phải đổi

Một lần sửa cấu trúc dữ liệu, cache hoặc thứ tự gọi trong lớp cha buộc sửa đồng loạt nhiều lớp con, dù **quy tắc nghiệp vụ của chúng không đổi**. Đây có thể là chi phí của **fragile base class** và liên quan **Shotgun Surgery**.

Nhưng thay đổi cùng nhau không tự chứng minh thiết kế sai: nếu hợp đồng chung thay đổi thật, các subtype hợp lệ cũng cần cập nhật.

### 3.5. Lớp con truy cập sâu nội bộ qua getter hoặc alias

Ngay cả khi mọi field là `private`, lớp cha có thể trả một collection mutable qua getter, cho phép lớp con sửa phần tử:

```java
List<Parcel> parcels = base.internalParcels();
parcels.clear();
```

Nếu getter trả chính dữ liệu nội bộ, việc thay `protected` thành `private` **chưa đủ**; cần xác định cách bảo vệ ownership và alias.

### 3.6. Kế thừa để “mượn code” nhưng tên kiểu không có quan hệ is-a

Một cách tính phí **EXPRESS** không nhất thiết là một phiên bản **STANDARD**. Nếu chỉ dùng `extends StandardShippingCalculator` để hưởng công thức `base + kilograms × rate`, hierarchy có thể đang diễn tả sai mô hình nghiệp vụ.

Tương tự, `CsvExporter extends PdfExporter` chỉ để dùng lại code ghi file có thể là dấu hiệu sai quan hệ, dù cả hai cùng xuất báo cáo.

## 4. Ví dụ xuyên suốt: giao nhanh kế thừa giao tiêu chuẩn

Giả sử ứng dụng tính phí cho một kiện/gói giao hàng, với các quy tắc **minh họa**:

- Mỗi `Parcel` có trọng lượng nguyên dương theo **gram**, cùng cờ `fragile` cho hàng dễ vỡ.
- Một yêu cầu phải có ít nhất một kiện.
- Trọng lượng tính phí bằng **số kilogram làm tròn lên** từ tổng gram của tất cả kiện.
- Giao **STANDARD**: phí gốc **20.000đ**, cộng **7.000đ cho mỗi kg tính phí**.
- Giao **EXPRESS**: phí gốc **40.000đ**, cộng **13.000đ cho mỗi kg tính phí**.
- Nếu lô hàng có ít nhất một kiện dễ vỡ, **EXPRESS** cộng thêm **15.000đ**, còn STANDARD không cộng khoản này.
- Các phép tính dùng `long` và kiểm tra tràn số; không có giảm giá, thuế, vùng giao hoặc phí bảo hiểm trong ví dụ.

Đây là một **đặc tả để luyện refactoring**, không phải quy tắc giá của một đơn vị vận chuyển thật. Khi áp dụng vào hệ thống, phải xác nhận cách làm tròn, trọng lượng quy đổi theo kích thước, hiệu lực biểu phí và xử lý ngoại lệ.

### 4.1. Kiểu dữ liệu của một kiện

Ví dụ dùng Java 17:

```java
record Parcel(long weightGrams, boolean fragile) {
    Parcel {
        if (weightGrams <= 0L) {
            throw new IllegalArgumentException(
                "Parcel weight must be positive"
            );
        }
    }
}
```

Record chỉ chứa primitive nên một kiện được tạo thành công **không thể bị sửa trực tiếp** thông qua field mutable.

### 4.2. Trước: lớp tiêu chuẩn chứa cả dữ liệu lẫn thuật toán

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

class LegacyStandardShippingFee {
    protected final List<Parcel> parcels = new ArrayList<>();
    protected long baseFeeVnd = 20_000L;
    protected long feePerKgVnd = 7_000L;

    void addParcel(Parcel parcel) {
        parcels.add(Objects.requireNonNull(parcel, "parcel"));
    }

    long quoteVnd() {
        if (parcels.isEmpty()) {
            throw new IllegalArgumentException("Empty shipment");
        }

        long totalGrams = 0L;
        for (Parcel parcel : parcels) {
            totalGrams = Math.addExact(
                totalGrams, parcel.weightGrams()
            );
        }

        long kilograms = totalGrams / 1_000L
            + (totalGrams % 1_000L == 0L ? 0L : 1L);

        return Math.addExact(
            baseFeeVnd,
            Math.multiplyExact(kilograms, feePerKgVnd)
        );
    }
}
```

Lớp này chứa những thứ khác vai trò:

1. Danh sách kiện có thể thay đổi.
2. Biểu phí STANDARD.
3. Công thức tổng trọng lượng và làm tròn.
4. Cách tính tiền theo trọng lượng.

Chừng nào chỉ có STANDARD, thiết kế này có thể vận hành đúng trong một số bối cảnh. Nhưng lựa chọn lưu `protected` field tạo đường để subtype can thiệp.

### 4.3. Lớp EXPRESS chỉnh field của lớp STANDARD

```java
class LegacyExpressShippingFee extends LegacyStandardShippingFee {
    LegacyExpressShippingFee() {
        baseFeeVnd = 40_000L;
        feePerKgVnd = 13_000L;
    }

    @Override
    long quoteVnd() {
        long fee = super.quoteVnd();

        boolean hasFragileParcel = parcels.stream()
            .anyMatch(Parcel::fragile);

        return hasFragileParcel
            ? Math.addExact(fee, 15_000L)
            : fee;
    }
}
```

Tại sao đây là ứng viên **Inappropriate Intimacy**?

- `LegacyExpressShippingFee` **biết tên và ý nghĩa** hai field biểu phí của STANDARD.
- Nó **sửa trực tiếp** trạng thái phí mà lớp cha dùng để tính.
- Nó phải hiểu rằng `super.quoteVnd()` sẽ sử dụng những field ấy.
- Nó **đọc trực tiếp** danh sách `parcels` do lớp cha quản lý.
- Nếu lớp cha đổi cách lưu kiện, cập nhật cache hoặc công thức phí, EXPRESS có thể bị ảnh hưởng mà không có yêu cầu EXPRESS nào thay đổi.

Và còn một câu hỏi mô hình: **giao nhanh có thật là giao tiêu chuẩn hay chỉ là một loại chính sách phí khác?**

### 4.4. Kết quả theo yêu cầu minh họa

Một lô có hai kiện:

- Kiện A: 750 gram, không dễ vỡ.
- Kiện B: 1.300 gram, dễ vỡ.
- Tổng: **2.050 gram**, làm tròn thành **3 kg tính phí**.

Kết quả:

| Cách giao | Công thức | Phí |
| --- | --- | ---: |
| STANDARD | 20.000 + 3 × 7.000 | **41.000đ** |
| EXPRESS | 40.000 + 3 × 13.000 + 15.000 | **94.000đ** |

Ở mức kết quả số, mã trước refactoring có thể tính đúng. Code smell nằm ở **sự phụ thuộc cấu trúc và nguy cơ thay đổi**, không nhất thiết ở phép toán ngay hiện tại.

## 5. Quan hệ kế thừa có phù hợp với hợp đồng không?

Trước khi thay thiết kế, cần trả lời hai nhóm câu hỏi: **is-a** và **sự thay thế được**.

### 5.1. “EXPRESS là STANDARD” có đúng về ngữ nghĩa?

Nếu một phương thức nhận `LegacyStandardShippingFee` với hợp đồng “luôn áp dụng biểu phí tiêu chuẩn”, truyền `LegacyExpressShippingFee` có thể làm caller bị sai giả định:

```java
long standardFeeForOneKg(LegacyStandardShippingFee calculator) {
    calculator.addParcel(new Parcel(1_000L, false));
    return calculator.quoteVnd();
}
```

Caller có thể mong **27.000đ** theo biểu phí STANDARD, nhưng nếu truyền subclass EXPRESS nó nhận **53.000đ**.

Điều đó là vi phạm khả năng thay thế **nếu** kiểu cha đã cam kết biểu phí STANDARD. Nếu kiểu cha chỉ cam kết chung “trả phí theo một tariff tùy implementation”, con số khác nhau có thể vẫn đúng. Phải xem **hợp đồng thực**, không suy luận từ tên class hoặc chênh lệch giá riêng lẻ.

### 5.2. Liskov Substitution Principle (LSP) như một câu hỏi thực tế

Nguyên tắc thay thế gợi ý:

> Khi caller làm việc thông qua kiểu cha, thay instance bằng subtype không được phá những kỳ vọng hợp lệ về **tiền điều kiện, hậu điều kiện và bất biến**.

Trong ví dụ, hãy hỏi:

- Kiểu cha có hứa biểu phí tiêu chuẩn cụ thể không?
- Phải có ít nhất một kiện trước khi tính là tiền điều kiện của mọi implementation?
- `quoteVnd()` có phải thao tác chỉ đọc không, hay có thể đổi trạng thái?
- Phí có luôn không âm và tính theo một snapshot của các kiện không?
- Nếu lớp cha cho phép cộng kiện sau khi báo giá, subtype có phải giữ hành vi đó không?
- Có consumer bên ngoài dựa vào việc `ExpressShippingFee` là một `StandardShippingFee` không?

**Không kết luận LSP chỉ bằng việc subclass override một phương thức.** Chỉ có thể đánh giá khi biết hợp đồng của kiểu cha và caller.

### 5.3. Trách nhiệm độc lập thường phù hợp với composition

Trong ví dụ, **quy tắc lựa chọn biểu phí** là chiều thay đổi độc lập với **nội dung lô hàng** và **việc tạo báo giá**. Một thiết kế gồm `ShippingBatch`, `ShippingFeePolicy` và `DeliveryQuoteService` có thể biểu diễn các trách nhiệm rõ hơn.

## 6. Tách nguồn dữ liệu: lô hàng sở hữu danh sách kiện

Bước đầu tiên không phải tạo hàng loạt interface; hãy xác định **ai sở hữu dữ liệu**.

```java
import java.util.List;
import java.util.Objects;

record ShippingBatch(List<Parcel> parcels) {
    ShippingBatch {
        Objects.requireNonNull(parcels, "parcels");
        if (parcels.isEmpty()) {
            throw new IllegalArgumentException("Empty shipment");
        }
        parcels = List.copyOf(parcels);
    }

    long totalWeightGrams() {
        long grams = 0L;
        for (Parcel parcel : parcels) {
            grams = Math.addExact(grams, parcel.weightGrams());
        }
        return grams;
    }

    long billableKilograms() {
        long grams = totalWeightGrams();

        long whole = grams / 1_000L;
        long extra = grams % 1_000L == 0L ? 0L : 1L;

        return Math.addExact(whole, extra);
    }

    boolean hasFragileParcel() {
        return parcels.stream().anyMatch(Parcel::fragile);
    }
}
```

Một `ShippingBatch`:

- Chỉ nhận danh sách kiện không rỗng.
- Có snapshot danh sách không thể chỉnh sửa bằng API của `List`.
- Chứa `Parcel` bất biến nên không làm lộ đối tượng phần tử mutable trong ví dụ.
- Có phương thức tên miền rõ: `totalWeightGrams()`, `billableKilograms()`, `hasFragileParcel()`.
- Sở hữu phép cộng trọng lượng và làm tròn kg, **không sở hữu chính sách giá**.

**Lưu ý:** `List.copyOf` là sao chép **nông**. Thiết kế này an toàn trong ví dụ vì phần tử `Parcel` bất biến. Nếu phần tử chứa một mảng hoặc collection mutable, phải xem xét thêm cách bảo vệ phần tử.

**Lưu ý hiệu năng:** các truy vấn này có thể duyệt danh sách lặp lại. Với lô hàng rất lớn hoặc luồng nhạy cảm hiệu năng, có thể đo và cân nhắc cache có owner hoặc tạo một snapshot `WeightFacts` bất biến. Không tối ưu trước khi có bằng chứng.

## 7. Trích chính sách phí: hợp đồng nhỏ, không lộ field

Khi STANDARD và EXPRESS thật sự là hai biến thể được hỗ trợ, ta có thể dùng một hợp đồng có tên:

```java
interface ShippingFeePolicy {
    long feeVnd(ShippingBatch batch);
}
```

Ý nghĩa của hợp đồng:

- Đầu vào là một lô hàng đã được tạo hợp lệ.
- Kết quả là phí VND theo chính sách cụ thể.
- Policy không sửa danh sách kiện của lô hàng.
- Lỗi số học hoặc dữ liệu chưa hợp lệ phải được xử lý theo hợp đồng đã định.
- Không yêu cầu caller biết base fee hoặc fee-per-kg được lưu thế nào.

### 7.1. Chính sách STANDARD

```java
import java.util.Objects;

final class StandardShippingFeePolicy implements ShippingFeePolicy {
    @Override
    public long feeVnd(ShippingBatch batch) {
        Objects.requireNonNull(batch, "batch");

        long kilograms = batch.billableKilograms();

        return Math.addExact(
            20_000L,
            Math.multiplyExact(kilograms, 7_000L)
        );
    }
}
```

### 7.2. Chính sách EXPRESS

```java
import java.util.Objects;

final class ExpressShippingFeePolicy implements ShippingFeePolicy {
    @Override
    public long feeVnd(ShippingBatch batch) {
        Objects.requireNonNull(batch, "batch");

        long kilograms = batch.billableKilograms();

        long fee = Math.addExact(
            40_000L,
            Math.multiplyExact(kilograms, 13_000L)
        );

        return batch.hasFragileParcel()
            ? Math.addExact(fee, 15_000L)
            : fee;
    }
}
```

So với subclass cũ:

- EXPRESS không sửa `baseFeeVnd` hoặc `feePerKgVnd` của STANDARD.
- EXPRESS không biết `ArrayList` của STANDARD tồn tại hay tên field là gì.
- Cả hai policy dùng **các truy vấn công khai có nghĩa** của `ShippingBatch`.
- Lô hàng không phải subtype của policy, và policy không phải subtype của service điều phối.

Có một chút lặp giữa hai công thức phí: `base + kilograms × rate`. **Có phải Duplicate Code cần trích ngay không?** Chưa chắc. Nếu cùng một quy tắc toán học với thay đổi chung và xuất hiện nhiều nơi, có thể trích một helper thuần. Nếu chỉ hai dòng rõ ràng và biểu phí thay đổi độc lập, tạo thêm hierarchy hoặc framework để tránh hai phép `Math.addExact` có thể là **Premature Generalization**.

### 7.3. Khi có một phép tính chung đáng trích

Nếu nhiều chính sách được xác nhận cùng dùng cách tính `base + kg × rate`, có thể chọn một hàm thuần:

```java
final class WeightBasedFeeFormula {
    private WeightBasedFeeFormula() {}

    static long calculateVnd(
            long baseFeeVnd,
            long feePerKilogramVnd,
            long kilograms
    ) {
        if (baseFeeVnd < 0 || feePerKilogramVnd < 0 || kilograms <= 0) {
            throw new IllegalArgumentException("Invalid fee inputs");
        }

        return Math.addExact(
            baseFeeVnd,
            Math.multiplyExact(feePerKilogramVnd, kilograms)
        );
    }
}
```

Đây là **lựa chọn bổ sung**, không bắt buộc phải dùng cùng ví dụ chính nếu hai công thức còn đơn giản. Hàm chung nhận **giá trị qua tham số**, không buộc EXPRESS thừa kế field của STANDARD.

Đừng đưa phụ phí dễ vỡ vào một `UniversalShippingEngine` đầy cờ tùy chọn nếu chưa có nhu cầu rõ. Mục tiêu là **chia sẻ đúng quy tắc**, không chia sẻ mọi chi tiết triển khai.

## 8. Kết hợp policy vào service điều phối

```java
import java.util.Objects;

record ShippingQuote(long totalWeightGrams, long feeVnd) {}

final class DeliveryQuoteService {
    private final ShippingFeePolicy feePolicy;

    DeliveryQuoteService(ShippingFeePolicy feePolicy) {
        this.feePolicy =
            Objects.requireNonNull(feePolicy, "feePolicy");
    }

    ShippingQuote quote(ShippingBatch batch) {
        Objects.requireNonNull(batch, "batch");

        return new ShippingQuote(
            batch.totalWeightGrams(),
            feePolicy.feeVnd(batch)
        );
    }
}
```

Lắp ráp ở nơi lựa chọn dịch vụ (composition root):

```java
import java.util.List;

ShippingBatch batch = new ShippingBatch(
    List.of(
        new Parcel(750L, false),
        new Parcel(1_300L, true)
    )
);

DeliveryQuoteService standard = new DeliveryQuoteService(
    new StandardShippingFeePolicy()
);

DeliveryQuoteService express = new DeliveryQuoteService(
    new ExpressShippingFeePolicy()
);

ShippingQuote standardQuote = standard.quote(batch); // 41_000 VND
ShippingQuote expressQuote = express.quote(batch);   // 94_000 VND
```

**Ai chịu trách nhiệm gì?**

| Thành phần | Trách nhiệm | Không cần biết |
| --- | --- | --- |
| `Parcel` | Dữ liệu của một kiện và bất biến trọng lượng | Phí STANDARD/EXPRESS |
| `ShippingBatch` | Nội dung lô hàng, tổng gram, kg tính phí, có kiện dễ vỡ | Biểu phí hoặc nơi gửi báo giá |
| `ShippingFeePolicy` | Hợp đồng quyết định phí | Cấu trúc `protected` field của một policy khác |
| `StandardShippingFeePolicy` | Biểu phí STANDARD | Chi tiết lưu trữ của EXPRESS |
| `ExpressShippingFeePolicy` | Biểu phí EXPRESS và phụ phí dễ vỡ | Các trường nội bộ của STANDARD |
| `DeliveryQuoteService` | Phối hợp input và policy để tạo báo giá | Thuật toán nội bộ của policy |

Điều được làm rõ là **ranh giới sở hữu dữ liệu và quy tắc**, không phải số lượng lớp giảm. Trong ví dụ sau refactor, số class có thể **nhiều hơn** nhưng phụ thuộc giữa các biến thể **ít nhạy với thay đổi nội bộ** hơn.

## 9. Sơ đồ phụ thuộc trước và sau

```mermaid
flowchart TD
    subgraph Before["Trước: EXPRESS kế thừa STANDARD"]
        E1["LegacyExpressShippingFee"] -->|"extends"| S1["LegacyStandardShippingFee"]
        E1 -. "đọc protected parcels" .-> P1["parcels"]
        E1 -. "gán protected baseFee/perKg" .-> R1["field biểu phí"]
        S1 --> P1
        S1 --> R1
    end
    subgraph After["Sau: hai policy độc lập"]
        Q["DeliveryQuoteService"] -->|"có một"| I["ShippingFeePolicy"]
        I --> STD["StandardShippingFeePolicy"]
        I --> EXP["ExpressShippingFeePolicy"]
        STD -->|"đọc public query"| B["ShippingBatch"]
        EXP -->|"đọc public query"| B
    end
```

Các mũi tên giữa interface và implementation ở sơ đồ sau chỉ quan hệ **cùng hợp đồng**, không có nghĩa service tạo hoặc sử dụng cả hai cùng lúc. Khi chạy, một instance service nhận **một implementation đã chọn**.

Một cách diễn đạt ngắn:

- **Trước:** EXPRESS biết cách STANDARD được cài đặt.
- **Sau:** EXPRESS chỉ biết dữ liệu lô hàng và **quy tắc riêng của mình**.

## 10. Kiểm chứng hành vi bằng JUnit 5

Refactoring cấu trúc cần bảo vệ các trường hợp có ý nghĩa nghiệp vụ trước khi chạm vào hierarchy.

### 10.1. Bảng trường hợp biên

| Dữ liệu | Kg tính phí | STANDARD | EXPRESS | Vì sao test? |
| --- | ---: | ---: | ---: | --- |
| 1.000g, không dễ vỡ | 1 | 27.000đ | 53.000đ | Đúng ranh giới kg |
| 1.001g, không dễ vỡ | 2 | 34.000đ | 66.000đ | Vừa vượt ranh giới kg |
| 750g + 1.300g, kiện thứ hai dễ vỡ | 3 | 41.000đ | 94.000đ | Cộng tổng trước khi làm tròn, phụ phí |
| 2.000g, dễ vỡ | 2 | 34.000đ | 81.000đ | Phụ phí chỉ áp dụng EXPRESS |
| Danh sách trống | Không áp dụng | Ngoại lệ | Ngoại lệ | Input không hợp lệ |
| Trọng lượng 0 hoặc âm | Không áp dụng | Ngoại lệ khi tạo Parcel | Ngoại lệ khi tạo Parcel | Bất biến của dữ liệu |
| Tổng gram tràn `long` | Không áp dụng | Ngoại lệ số học | Ngoại lệ số học | Không wrap thành phí sai |

Với 2.000g dễ vỡ, EXPRESS = 40.000 + 2 × 13.000 + 15.000 = **81.000đ**. Đây là test chặn lỗi quên phụ phí hoặc áp dụng phụ phí cho sai loại giao.

### 10.2. Test policy mới

Các test sau dùng những class Java 17 từ mục 4–8:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy standard =
        new StandardShippingFeePolicy();
    private final ShippingFeePolicy express =
        new ExpressShippingFeePolicy();

    private ShippingBatch batch(long grams, boolean fragile) {
        return new ShippingBatch(
            List.of(new Parcel(grams, fragile))
        );
    }

    @Test
    void oneKilogramUsesOneBillableKilogram() {
        assertEquals(27_000L, standard.feeVnd(batch(1_000L, false)));
        assertEquals(53_000L, express.feeVnd(batch(1_000L, false)));
    }

    @Test
    void oneExtraGramRoundsUpToTwoKilograms() {
        assertEquals(34_000L, standard.feeVnd(batch(1_001L, false)));
        assertEquals(66_000L, express.feeVnd(batch(1_001L, false)));
    }

    @Test
    void sumsParcelWeightsBeforeRounding() {
        ShippingBatch shipment = new ShippingBatch(
            List.of(
                new Parcel(750L, false),
                new Parcel(1_300L, true)
            )
        );

        assertEquals(2_050L, shipment.totalWeightGrams());
        assertEquals(3L, shipment.billableKilograms());
        assertEquals(41_000L, standard.feeVnd(shipment));
        assertEquals(94_000L, express.feeVnd(shipment));
    }

    @Test
    void fragileSurchargeOnlyAppliesToExpress() {
        ShippingBatch shipment = batch(2_000L, true);

        assertEquals(34_000L, standard.feeVnd(shipment));
        assertEquals(81_000L, express.feeVnd(shipment));
    }

    @Test
    void rejectsEmptyBatchAndNonPositiveParcelWeight() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new ShippingBatch(List.of())
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> new Parcel(0L, false)
        );
    }

    @Test
    void failsOnOverflowInsteadOfWrapping() {
        ShippingBatch shipment = new ShippingBatch(
            List.of(
                new Parcel(Long.MAX_VALUE, false),
                new Parcel(1L, false)
            )
        );

        assertThrows(
            ArithmeticException.class,
            shipment::totalWeightGrams
        );
    }
}
```

Test này mô tả **hợp đồng của ví dụ**; nó không chứng minh hệ thống thật đã được kiểm thử hoặc chính sách phí là hợp lệ trong mọi vùng.

### 10.3. Test tính độc lập và đóng gói

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ShippingBatchIsolationTest {
    @Test
    void externalListChangesDoNotModifyBatch() {
        List<Parcel> original = new ArrayList<>();
        original.add(new Parcel(1_000L, false));

        ShippingBatch batch = new ShippingBatch(original);
        original.add(new Parcel(2_000L, true));

        assertEquals(1_000L, batch.totalWeightGrams());
        assertEquals(1L, batch.billableKilograms());

        assertThrows(
            UnsupportedOperationException.class,
            () -> batch.parcels().add(new Parcel(100L, false))
        );
    }

    @Test
    void servicesUseTheirOwnPolicyWithoutSharedRateFields() {
        ShippingBatch batch = new ShippingBatch(
            List.of(new Parcel(1_000L, false))
        );

        DeliveryQuoteService standard =
            new DeliveryQuoteService(new StandardShippingFeePolicy());
        DeliveryQuoteService express =
            new DeliveryQuoteService(new ExpressShippingFeePolicy());

        assertEquals(27_000L, standard.quote(batch).feeVnd());
        assertEquals(53_000L, express.quote(batch).feeVnd());
        assertEquals(27_000L, standard.quote(batch).feeVnd());
    }
}
```

Test thứ hai cho thấy hai policy có thể cùng hoạt động mà không sửa một cặp `baseFee/perKg` chia sẻ, nhưng **không tự chứng minh an toàn concurrency của toàn hệ thống**. Các dependency hoặc database bên ngoài vẫn cần kiểm tra riêng.

### 10.4. Cần test nào ngoài unit test?

Nếu lớp cũ được dùng trong API, framework hoặc vận hành thực, cần kiểm chứng bổ sung:

- DI registration có chọn đúng implementation cho STANDARD và EXPRESS không?
- Consumer có còn gọi constructor, `addParcel()`, `quoteVnd()` cũ không?
- Có mã ngoài repo dùng lớp EXPRESS qua kiểu cha STANDARD không?
- Reflection, serialization, plugin hoặc framework có phụ thuộc **tên lớp hoặc hierarchy** không?
- Báo giá được tính ở thời điểm nào, phí chốt có được lưu để không bị đổi theo biểu phí mới không?
- Dữ liệu và số tiền bất thường có gây overflow, double charge hoặc trạng thái không nhất quán không?

**Unit test xanh chưa đủ khẳng định việc xóa kế thừa là thay đổi tương thích ở mọi ranh giới.**

## 11. Composition không tự chữa coupling nếu vẫn lộ nội bộ

Hãy cẩn thận với một bản refactor chỉ đổi `extends` thành field nhưng giữ nguyên việc chọc sâu vào trạng thái collaborator:

```java
final class ExpressQuoteService {
    private final LegacyStandardShippingFee standard;

    ExpressQuoteService(LegacyStandardShippingFee standard) {
        this.standard = standard;
    }

    long quoteVnd() {
        // Giả sử một API như sau tồn tại: đây vẫn là coupling sâu.
        standard.setBaseFeeVnd(40_000L);
        standard.setFeePerKgVnd(13_000L);
        return standard.quoteVnd();
    }
}
```

Đây là **mã phác thảo về một API giả định**, không tương thích trực tiếp với lớp trước vì bản trước không định nghĩa setter. Điểm cần rút ra là: **composition trên hình thức nhưng vẫn thao tác field thông qua setter rộng** không làm giảm Inappropriate Intimacy.

Thậm chí nó có thể nguy hiểm nếu hai service cùng giữ tham chiếu tới một calculator mutable và cùng thay đổi biểu phí.

### Cần thay đổi hợp đồng, không chỉ cú pháp

Thiết kế tốt hơn nên:

- Cho collaborator tự sở hữu **bất biến và trạng thái riêng**.
- Cung cấp phương thức phản ánh **kết quả/hành động có ý nghĩa**, như `feeVnd(batch)`.
- Tránh cho bên ngoài thay hàng loạt field nội bộ để “thiết lập một chế độ”.
- Tách cấu hình có ý nghĩa thành value object nếu policy thật sự nhận cấu hình.
- Tránh trả reference mutable mà người dùng có thể sửa ngầm.

**Composition chỉ thực sự đem lại lợi ích khi phụ thuộc được thu hẹp về một hợp đồng ổn định.**

## 12. Kế thừa vẫn có thể là lựa chọn đúng

“Prefer composition over inheritance” là nguyên tắc định hướng, không phải lệnh cấm.

### 12.1. Một hệ phân loại thật sự

Ví dụ kiểu kết quả:

```java
sealed interface PaymentOutcome
    permits Approved, Declined {}

record Approved(String authorizationCode)
    implements PaymentOutcome {}

record Declined(String reasonCode)
    implements PaymentOutcome {}
```

Hai kiểu là **biến thể hợp lệ của một hợp đồng chung**. Kế thừa kiểu qua interface giúp phân loại chính xác và an toàn hơn so với một object chứa nhiều flag/field tùy chọn.

Đây là **subtyping**, không phải kế thừa triển khai có `protected` mutable field. Composition vẫn có thể được sử dụng ở một lớp khác nhận `PaymentOutcome`.

### 12.2. Framework cung cấp hook được thiết kế để override

Một framework hoặc thư viện có thể chủ đích định nghĩa:

```java
abstract class ExportPipeline {
    final byte[] export(Document document) {
        validate(document);
        return encode(document);
    }

    protected void validate(Document document) {
        // Một kiểm tra cơ sở có hợp đồng ổn định.
    }

    protected abstract byte[] encode(Document document);
}
```

Đây là **ví dụ khung cấu trúc**, với `Document` được giả định là kiểu trong miền bài toán. Nếu `export()` bảo đảm bất biến, còn `encode()` là hook rõ ràng, lớp con có thể chỉ override điểm mở rộng **đã được công bố**.

Cần xem:

- Hook có cam kết nào về đầu vào và đầu ra?
- Có cho phép override làm yếu hậu điều kiện không?
- Bản cập nhật framework có bảo toàn hợp đồng của hook không?
- Có phải dùng `protected` state trực tiếp để override không?
- Có test hợp đồng chạy chung cho mọi implementation không?

Khi framework buộc subclass và đã có consumer phụ thuộc hierarchy, chuyển sang composition có thể phá contract mà không có lợi ích tương xứng.

### 12.3. Một subtype thực sự thay thế được

Một subclass có thể bổ sung hành vi mà không làm yếu điều kiện hợp lệ, không phá kết quả caller dựa vào và không biết chi tiết bên trong của parent. Trong trường hợp ấy, kế thừa có thể đơn giản và dễ hiểu hơn xây tầng delegation chỉ để tránh từ khóa `extends`.

**Đừng đánh giá bằng cú pháp:** cách tổ chức hợp đồng, bất biến và khả năng thay đổi mới là tiêu chí.

## 13. Quy trình quyết định: giữ kế thừa hay chuyển sang composition?

Đừng quyết định bằng một checklist duy nhất; hãy dùng các câu hỏi theo thứ tự.

### 13.1. Quan hệ is-a có thật không?

Một subtype có thể được sử dụng qua kiểu cha **đúng theo cam kết về hành vi** không? Hay nó chỉ “mượn” phương thức của cha vì hai thuật toán cùng có một bước?

Nếu chỉ tái sử dụng công thức, có thể trích **hàm thuần hoặc collaborator**.

### 13.2. Lớp con biết bao nhiêu về bên trong cha?

Kiểm tra:

- Số field `protected` được đọc/ghi.
- Số hook phụ thuộc thứ tự gọi và side effect.
- Có gán trực tiếp vào cấu trúc dữ liệu cha sở hữu không?
- Override có phải gọi `super` trước/sau theo một trình tự không được mô tả?
- Nếu cha chuyển một field thành private và thay implementation, con có vẫn dùng được hợp đồng công khai không?

Nếu thay implementation nội bộ của cha khiến lớp con vỡ hàng loạt, tính gắn kết có thể quá sâu.

### 13.3. Những chiều biến thể là độc lập hay phụ thuộc nhau?

Trong ví dụ giao hàng:

- Lô hàng thay đổi theo số kiện và trọng lượng.
- Biểu phí STANDARD/EXPRESS thay đổi theo chính sách vận chuyển.
- Việc tạo `ShippingQuote` là bước điều phối.

Ba chiều này có thể tiến hóa độc lập. Composition dễ biểu diễn ranh giới ấy hơn một hierarchy “EXPRESS extends STANDARD”.

### 13.4. Hợp đồng công khai có cần giữ không?

Nếu code chỉ dùng nội bộ, chuyển tương đối đơn giản. Nếu thư viện đã phát hành lớp cha/con, cần kiểm tra:

- Chữ ký constructor và method.
- Quan hệ `instanceof`, ép kiểu hoặc subtype trong API.
- Framework, DI, serializer và plugin metadata.
- Test hoặc extension được khách hàng cung cấp.
- Chính sách phiên bản và deprecation.

Chuyển cấu trúc có thể **thay đổi ABI/API**, không còn là refactoring nội bộ giữ nguyên hành vi.

### 13.5. Chi phí composition có xứng đáng không?

Nếu chỉ có một hành vi ổn định, tạo interface/registry/factory nhiều lớp có thể không có lợi. Nếu nhiều policy thật sự thay đổi độc lập, composition có thể giảm coupling đáng kể.

Cần đánh giá **chi phí nhận thức**, không chỉ số lớp và LOC.

## 14. Bảng quyết định gợi ý

| Bằng chứng | Nghiêng về kế thừa | Nghiêng về composition |
| --- | --- | --- |
| Có quan hệ subtype thật | Có, nếu LSP được kiểm chứng | Không bắt buộc |
| Chỉ muốn dùng chung một phép tính | Ít thuyết phục | Hàm thuần/collaborator thường rõ hơn |
| Subclass ghi nhiều `protected` field | Rủi ro cao | Có cơ hội đóng gói trạng thái và policy |
| Có hook ổn định được framework công bố | Có thể hợp lý | Cần adapter nếu muốn đổi mà vẫn tương thích |
| Có nhiều biến thể chính sách độc lập | Có thể dùng subtype của interface | Policy qua composition thường dễ đổi |
| Lớp cha có public consumer và plugin con | Đổi hierarchy có rủi ro | Chỉ chuyển theo lộ trình tương thích |
| Chỉ có một implementation nội bộ ổn định | Có thể không cần hierarchy | Có thể dùng trực tiếp class cụ thể |
| Cần thay policy theo cấu hình/runtime | Inheritance khó đổi đối tượng đã tạo | Composition qua DI/factory thuận tiện |
| Các lớp con phải hiểu thứ tự helper nội bộ | Dấu hiệu fragile base class | Hợp đồng dữ liệu rõ có thể giảm coupling |
| Test cần dựng một cây kế thừa phức tạp | Gợi ý xem lại | Policy/unit test có thể rõ hơn |
| Composition tạo hàng chục forwarder | Kế thừa hoặc thiết kế đơn giản hơn có thể tốt | Cần xem lại điểm mở rộng, tránh Middle Man |

Không áp dụng ma trận như công thức điểm số. **Một ràng buộc tương thích hoặc bất biến trọng yếu** có thể quan trọng hơn nhiều ưu điểm nhỏ khác.

## 15. Bản đồ phụ thuộc và “bằng chứng thay đổi”

Để chứng minh lớp con đang phụ thuộc nội bộ, ghi một bản đồ ngắn.

| Thành phần | Đọc gì? | Ghi gì? | Biết chi tiết nào của bên khác? |
| --- | --- | --- | --- |
| `LegacyStandardShippingFee` | `parcels`, `baseFeeVnd`, `feePerKgVnd` | Danh sách kiện qua `addParcel()` | Quy tắc chung trộn với STANDARD |
| `LegacyExpressShippingFee` | `parcels` và kết quả `super.quoteVnd()` | Hai field biểu phí của lớp cha | Cấu trúc phí và nơi lưu danh sách của STANDARD |
| `ShippingBatch` | Các kiện riêng của mình | Không sửa sau khi tạo | Không biết policy |
| `StandardShippingFeePolicy` | Trọng lượng tính phí qua API của batch | Không | Chỉ biết hợp đồng của `ShippingBatch` |
| `ExpressShippingFeePolicy` | Trọng lượng và cờ dễ vỡ qua API batch | Không | Không biết implementation của STANDARD |
| `DeliveryQuoteService` | Tổng gram và kết quả policy | Không có mutable working field | Biết `ShippingFeePolicy.feeVnd`, không biết cấu trúc rate |

Thêm một thử nghiệm thay đổi có cơ sở:

> “Nếu STANDARD thêm phí theo vùng nhưng EXPRESS không đổi, lớp EXPRESS có phải sửa hoặc chịu tác động vô tình không?”

Ở hierarchy cũ, nếu phí theo vùng được thêm vào `LegacyStandardShippingFee.quoteVnd()`, `LegacyExpressShippingFee.quoteVnd()` vẫn gọi `super.quoteVnd()` và **có thể nhận thêm phí không đúng hợp đồng EXPRESS**.

Ở thiết kế mới, `StandardShippingFeePolicy` có thể thay đổi độc lập, còn EXPRESS không phải gọi code của STANDARD. Nhưng nếu cả hai chính sách cùng sử dụng một helper công thức mới, việc thay helper ấy vẫn cần kiểm chứng phạm vi sử dụng.

**Composition giảm coupling ở một số trục; không tạo miễn nhiễm với mọi thay đổi chung.**

## 16. Thử kịch bản thay đổi trước khi quyết định refactor

Một *change scenario* là phép thử thiết kế trên yêu cầu cụ thể. Không cần dựng nhiều biến thể viễn tưởng.

### Kịch bản A — Chỉ STANDARD đổi phí gốc

Đặc tả mới của STANDARD: phí gốc 25.000đ, phí mỗi kg giữ 7.000đ; EXPRESS không đổi.

Hãy quan sát:

- Trong bản cũ, thay giá trị default ở lớp cha có làm EXPRESS đổi theo không?
- Subclass có override giá trị đủ ổn định không, hay nó phụ thuộc field tên cũ?
- Trong bản composition, có thể sửa một policy và test EXPRESS vẫn xanh không?

**Điều muốn kiểm chứng:** quyết định STANDARD có nơi sở hữu tách biệt.

### Kịch bản B — EXPRESS đổi phụ phí dễ vỡ

Đặc tả mới: phụ phí dễ vỡ tăng từ 15.000đ lên 20.000đ.

Nếu sửa đúng một policy EXPRESS, còn STANDARD không cần thay, composition phù hợp với nhu cầu.

Nhưng **không làm thay đổi chính sách ngay trong refactoring**: hãy tách một thay đổi nghiệp vụ sau khi xác minh cấu trúc đã chuyển thành công.

### Kịch bản C — Bổ sung Giao hỏa tốc với thuật toán khác

Một loại SAME_DAY thật sự xuất hiện với cách tính theo khung giờ và quãng đường.

- Nếu kế thừa `StandardShippingFee`, lớp con có thể phải override hầu hết thuật toán và không cần các trường phí theo kg.
- Nếu composition, có thể bổ sung một implementation policy theo hợp đồng phù hợp.
- Tuy nhiên, nếu đầu vào `ShippingBatch` không có quãng đường/thời gian, không nên nhét dữ liệu optional vào mọi object chỉ để hỗ trợ chính sách mới. Có thể cần một value object yêu cầu báo giá khác với hợp đồng được xác nhận.

**Điểm quan trọng:** composition tạo điều kiện tiến hóa, nhưng không bảo đảm một interface ban đầu phù hợp với mọi bài toán tương lai.

### Kịch bản D — Framework yêu cầu subclass

Một library cũ cho phép người dùng tự viết:

```java
class CustomShippingFee extends LegacyStandardShippingFee {
    // Extension theo hợp đồng được tài liệu công bố.
}
```

Nếu class library là API công khai, xóa `extends` có thể phá plugin đang tồn tại. Cần lập kế hoạch compatibility/deprecation và migration, không dùng kết quả unit test nội bộ làm bằng chứng đủ.

## 17. Lộ trình chuyển an toàn từ kế thừa sang composition

Một refactor lớn nên được chia thành các bước kiểm chứng được.

1. **Khoanh hợp đồng hiện tại.** Liệt kê kết quả, lỗi, constructor, method, thứ tự tính và các điểm mở rộng của lớp cha/con.
2. **Lập bản đồ `protected` access.** Tìm những field/hook subclass đang đọc/ghi và mục đích thật của chúng.
3. **Kiểm tra is-a/LSP.** Hỏi caller thực sự mong gì khi dùng kiểu cha; ghi rõ các giả định có thể bị phá.
4. **Bổ sung characterization test.** Bảo vệ STANDARD/EXPRESS, rounding, phụ phí, input sai, overflow, trạng thái sau nhiều lần gọi.
5. **Tách dữ liệu khỏi policy.** Giới thiệu `ShippingBatch` hoặc value object có owner và bất biến rõ, chưa đổi biểu phí.
6. **Trích hợp đồng cho phép tính cần thay thế.** Tạo policy cụ thể hoặc interface hẹp khi nhiều biến thể có thật.
7. **Chuyển một caller theo đợt.** Lắp ráp policy ở ranh giới phù hợp, không cho caller gán `protected` field.
8. **Kiểm tra API và runtime.** DI, plugin, reflection, serialization, public consumer, cấu hình và dữ liệu lịch sử theo phạm vi ảnh hưởng.
9. **Giữ tương thích khi cần.** Một adapter tạm hoặc deprecation có thể hợp lý; tránh tồn tại hai nguồn sự thật lâu dài.
10. **Loại hierarchy thừa sau khi đủ điều kiện.** Khi caller đã chuyển và hợp đồng cho phép, xóa đường cũ; không tự động xóa hook vẫn được consumer dùng.
11. **Đọc lại cấu trúc sau thay đổi.** Đã giảm sự hiểu biết về internals chưa? Có tạo Middle Man, Long Parameter List hoặc generalization thừa không?
12. **Dừng khi mục tiêu đạt.** Không tiếp tục tách những helper nhỏ không còn mang lại giá trị kiểm chứng được.

### Vì sao adapter chuyển tiếp vẫn có thể cần?

Trong giai đoạn migration, một lớp cũ có thể giữ API `addParcel()` / `quoteVnd()` nhưng chuyển việc tính phí sang policy mới.

Đó có thể là một **compatibility shim có lý do tồn tại**, dù thân lớp chỉ làm trung gian. Tuy nhiên, nếu vẫn giữ subtype relation cho consumer ngoài, phải bảo toàn cả **mối quan hệ kiểu**, không chỉ tên method. Một adapter độc lập không tự thay thế được quan hệ `extends` cũ.

Không nên đánh dấu hoàn tất việc gỡ kế thừa cho đến khi các ràng buộc tương thích đã được xử lý hoặc có quyết định breaking change được phê duyệt.

## 18. Các nguy cơ đặc thù khi chuyển cấu trúc

### 18.1. Đổi thời điểm phát hiện lỗi

Trước refactor, object mutable có thể cho phép tạo trước rồi thêm kiện, chỉ báo lỗi khi `quoteVnd()` trên danh sách trống. Sau refactor, `ShippingBatch` từ chối danh sách trống **ngay ở constructor**.

Với **đường gọi báo giá hợp lệ**, kết quả có thể tương đương. Nhưng **API và thời điểm ném lỗi** có thể khác. Nếu consumer cũ dựa vào việc có thể tạo một calculator rỗng và thêm kiện theo thời gian, chuyển sang immutable batch là thay đổi hợp đồng cấu trúc cần được xử lý.

Đừng mô tả điều đó là “refactoring hoàn toàn giữ nguyên mọi hành vi bên ngoài”.

### 18.2. Tính nhất quán trong một lần báo giá

Một `ShippingBatch` bất biến giúp policy sử dụng một tập kiện không bị sửa bởi caller trong ví dụ. Nhưng nếu quy tắc phí đến từ provider cập nhật lúc chạy, còn phải chọn **một phiên bản biểu phí** cho toàn bộ lần báo giá.

Nếu chính sách và phụ phí bị cập nhật riêng, có thể đọc hai phiên bản không nhất quán. Composition không thay thế thiết kế snapshot/version.

### 18.3. Đồng thời và trạng thái được chia sẻ

Calculator cũ giữ `ArrayList` mutable nên không an toàn nếu nhiều thread gọi `addParcel()` hoặc `quoteVnd()` trên cùng instance mà không đồng bộ.

Thiết kế mới với batch bất biến và policy không có mutable field có thể giảm rủi ro trộn dữ liệu giữa lời gọi. Nhưng:

- Một policy thực tế có thể gọi cache, database hoặc dịch vụ ngoài.
- Cùng request có thể bị chạy lặp, gây tác dụng phụ ở tầng khác.
- Version của biểu phí giữa nhiều JVM cần hợp đồng riêng.

Không kết luận “composition tự làm hệ thống thread-safe”.

### 18.4. Hiệu năng và cấp phát đối tượng

Composition có thể thêm một vài object hoặc lời gọi ảo. Trong phần lớn nghiệp vụ, đây có thể là chi phí chấp nhận được, nhưng không có quy luật tuyệt đối.

Nếu hot path tính giá cho hàng triệu lô hàng, cần đo **profiling, allocation, GC và latency** thực tế. Đừng giữ hierarchy phụ thuộc sâu chỉ vì dự đoán một lời gọi interface chậm; cũng đừng bỏ yêu cầu hiệu năng đã đo.

### 18.5. Phân quyền, giao dịch và cơ chế framework

Một method override có annotation hoặc proxy đặc biệt có thể là điểm thực thi kiểm tra quyền, transaction hoặc logging. Chuyển lời gọi sang collaborator làm thay đổi **đường đi qua proxy**.

Do đó cần kiểm tra:

- Annotation có hiệu lực ở đâu?
- Invocation qua proxy hay tự gọi trong cùng object?
- DI scope thay đổi không?
- Framework có quét subclass hoặc tên method không?
- Test tích hợp nào xác minh permission, transaction và interceptor?

Không đọc mỗi method body rồi kết luận chuyển vị trí là an toàn.

### 18.6. Kiểm thử thứ tự và lỗi khi có side effect

Nếu phép tính phí trong thực tế còn gọi hệ thống giao hàng, việc chuyển sang policy phải bảo vệ **thứ tự gọi**, retry và cách xử lý lỗi. Có thể giữ policy thuần, đặt adapter của đối tác ngoài ở tầng điều phối.

Việc chọn nơi tính phí không nên vô tình thay đổi lúc **ghi đơn, giữ tồn, thu tiền hoặc phát sự kiện**.

## 19. Liên hệ với các code smell khác trong module

| Code smell | Cách nó liên quan đến lựa chọn inheritance/composition |
| --- | --- |
| **Feature Envy / Misplaced Behavior** | Subclass hoặc service đọc quá nhiều dữ liệu thuộc nơi khác; cần xem lại owner của hành vi |
| **Inappropriate Intimacy** | Subclass biết field, hook, thứ tự gọi và bất biến triển khai của superclass |
| **Shotgun Surgery** | Sửa implementation cha khiến nhiều con hoặc caller phải thay dù nghiệp vụ chỉ đổi một policy |
| **Duplicate Code** | Trích công thức chung phải dựa trên cùng quy tắc, không gom các chính sách độc lập chỉ vì giống cú pháp |
| **Large Class** | Lớp cha chứa nhiều logic và trạng thái cho tất cả biến thể, có nhiều lý do thay đổi |
| **Long Method** | Một `quote()` khổng lồ xử lý validation, tính trọng lượng, phí, giao tiếp ngoài và logging |
| **Lazy Class / Middle Man** | Composition tạo quá nhiều lớp chỉ forward mà không bảo vệ hợp đồng hoặc ranh giới thật |
| **Primitive Obsession** | Dùng nhiều `long`/`String` không có đơn vị hoặc ý nghĩa; có thể cần `Weight`/`Money`/`DeliveryMode` |
| **Data Clumps** | Cặp `baseFee`/`perKg` hay đi cùng nhau có thể là một value object nếu có bất biến chung |
| **Mutable Data / Global Data** | `protected` mutable field hoặc cấu hình global được sửa từ nhiều nơi làm khó xác định owner |
| **Premature Generalization** | Xây registry, abstract factory và plugin interface cho biến thể chưa có bằng chứng |
| **Comments masking problems** | Comment “phải gọi super.prepare trước” có thể đang che một giao thức nội bộ mong manh |

Những smell này không đồng nghĩa nhau. Hãy phân biệt **triệu chứng** với **nguyên nhân thiết kế** và chỉ refactor đúng phạm vi cần thiết.

## 20. Bằng chứng từ mã, test, lịch sử và chỉ số

Một đánh giá đủ sức thuyết phục nên viết thành giả thuyết:

> “`LegacyExpressShippingFee` kế thừa `LegacyStandardShippingFee` chỉ để tái sử dụng phép tính `base + kg × rate`. Nó sửa hai `protected` field và đọc `parcels`, nên thay nội bộ STANDARD có thể ảnh hưởng EXPRESS. Tôi sẽ xác nhận quan hệ subtype, mọi caller và hợp đồng ngoại vi; test hành vi của hai biểu phí; sau đó thử tách dữ liệu và policy để kiểm tra có giảm coupling mà vẫn giữ kết quả hay không.”

### 20.1. Đọc mã nguồn và caller

Điều tra:

- Có bao nhiêu lớp con và chúng override phương thức nào?
- Có bao nhiêu lần truy cập `protected` field; là đọc, ghi hay cả hai?
- Các subclass có gọi `super` theo thứ tự không được công bố không?
- Có subtype nào phải tắt hoặc đảo hành vi nền?
- Parent có bị dùng như **kiểu nghiệp vụ cụ thể** hay một interface tổng quát?
- Caller có ép kiểu, kiểm tra `instanceof`, reflection, serialization hoặc registry phụ thuộc hierarchy không?
- Trách nhiệm nào thuộc dữ liệu, policy, điều phối hoặc hạ tầng?
- Có phương pháp đơn giản hơn như **tham số hóa một hàm thuần** không?

### 20.2. Test cần có

- Kết quả phí từng loại trên đầu vào biên.
- Các trường hợp có nhiều kiện và làm tròn tổng gram.
- Phụ phí dành cho đúng loại giao.
- Input trống, null, trọng lượng không hợp lệ và overflow.
- Các caller dùng policy theo hợp đồng chung.
- Tính độc lập giữa chính sách STANDARD và EXPRESS khi một bên đổi.
- Các tương tác framework/tích hợp và tương thích API nếu có.
- Hợp đồng không sửa dữ liệu ngoài ý muốn.

**Test xanh ở lớp policy không chứng minh caller công khai không bị phá khi hierarchy biến mất.**

### 20.3. Lịch sử thay đổi

Quan sát commit/PR và sự cố:

- Mỗi khi STANDARD thêm một bước tính, EXPRESS có cần sửa không?
- Có bug do lớp con bỏ qua bất biến hoặc override sai thứ tự?
- Vì sao inheritance được chọn lúc đầu: is-a hay chỉ code reuse?
- Có extension framework hoặc khách hàng đang dựa vào `protected` hook không?
- Có lúc các mức phí theo loại được yêu cầu thay đổi độc lập không?
- Có bản sao công thức ở nhiều lớp do tránh kế thừa không?

Không suy từ một lần cùng sửa hai file rằng chắc chắn có Shotgun Surgery; phải biết **quy tắc nghiệp vụ nào thực sự thay đổi**.

### 20.4. Chỉ số để định vị

| Tín hiệu/chỉ số | Giúp quan sát | Không tự chứng minh |
| --- | --- | --- |
| Số field `protected` lớp con đọc/ghi | Mức biết chi tiết triển khai của cha | Framework hook có thể được thiết kế hợp lệ |
| Độ sâu hierarchy | Chi phí theo dõi override và constructor | Hierarchy sâu chưa chắc sai nếu hợp đồng rõ |
| Tỷ lệ method bị override | Có thể lớp con không hưởng hành vi nền | Tỷ lệ cao đôi khi cần cho framework |
| Số lần `super.method()` phải gọi theo thứ tự | Coupling theo vòng đời, temporal coupling | Một template method có hook rõ vẫn ổn |
| Các commit sửa cha/con cùng nhau | Có thể lộ fragile base class | Cùng thay vì contract đổi là hợp lệ |
| Số nơi cần sửa khi thêm biến thể | Khả năng mở rộng và phụ thuộc | Thêm một tính năng thật có thể cần API/UI/test đổi hợp lệ |
| LOC/complexity/cognitive complexity | Vùng mã khó hiểu cần đọc kỹ | Không xác định owner bằng một ngưỡng số |
| Test setup phụ thuộc nhiều lớp cha/con | Chi phí kiểm thử hierarchy | Một framework test fixture có thể cần setup |
| Lỗi hồi quy từ subclass | Bằng chứng tác động bảo trì | Cần kiểm tra nguyên nhân cụ thể |
| Chi phí runtime của delegation | Đánh đổi hiệu năng | Phải đo trên workload thực, không suy đoán |

**Không có ngưỡng máy móc** như “hai lần truy cập `protected` là phải thay bằng composition” hoặc “mọi hierarchy sâu ba tầng đều sai”.

## 21. Sơ đồ chọn hướng cải thiện

```mermaid
flowchart TD
    A["Subclass phụ thuộc chi tiết nội bộ superclass"] --> B{"Có quan hệ is-a và hợp đồng subtype thật?"}
    B -->|"Chưa rõ"| C["Đọc caller, LSP, framework, lịch sử"]
    C --> B
    B -->|"Có"| D{"Hook/field nội bộ có hợp đồng mở rộng ổn định?"}
    D -->|"Có"| E["Cân nhắc giữ kế thừa, cải thiện API hook"]
    D -->|"Không"| F["Đóng gói trạng thái, thu hẹp protected access"]
    B -->|"Không; chỉ reuse code"| G["Thử tách dữ liệu + policy + composition"]
    F --> G
    G --> H["Viết characterization test và contract test"]
    E --> H
    H --> I{"Hành vi, API và ranh giới còn đúng?"}
    I -->|"Không"| J["Xem lại owner, tương thích hoặc hoàn tác"]
    I -->|"Có"| K{"Coupling giảm mà chi phí hợp lý?"}
    K -->|"Không"| L["Giữ thiết kế đơn giản hơn, tránh wrapper thừa"]
    K -->|"Có"| M["Dừng, ghi điều kiện mở rộng về sau"]
```

Khung quyết định này cố ý không bắt mọi nhánh đi đến composition. Một subtype hợp lệ có thể **giữ hierarchy** và chỉ cần cải thiện API mở rộng để tránh lộ mutable field.

## 22. Những ngộ nhận thường gặp

1. **“Kế thừa luôn xấu, composition luôn tốt.”** Phải xét hợp đồng subtype, ranh giới và chi phí thực.
2. **“Dùng `extends` nghĩa là Inappropriate Intimacy.”** Smell là sự phụ thuộc quá sâu vào nội bộ, không phải cú pháp kế thừa.
3. **“Đổi mọi field `protected` sang `private` là giải quyết xong.”** Subclass có thể vẫn chỉnh state qua getter/setter hoặc đang dựa vào hook không được mô tả.
4. **“Chỉ cần bọc superclass thành field để thành composition.”** Nếu vẫn gán những setter rộng và đọc chi tiết, coupling còn nguyên.
5. **“EXPRESS chắc chắn là subtype của STANDARD.”** Cần hợp đồng; “hai cách giao hàng” không có nghĩa một loại là phiên bản chuyên biệt của loại kia.
6. **“Có hai policy là bắt buộc xây plugin registry.”** Một interface nhỏ và composition root có thể đủ; đôi khi một switch rõ ràng còn phù hợp.
7. **“Bỏ kế thừa sẽ xóa Duplicate Code.”** Có thể sinh công thức bị sao chép; cần xem cùng tri thức nghiệp vụ hay chỉ trùng cú pháp.
8. **“Trích mọi dòng chung thành base class.”** Base class có thể trở thành Large Class hoặc làm nhiều biến thể chịu cùng thay đổi ngoài ý muốn.
9. **“Unit test phí xanh là có thể xóa API cha.”** Có thể còn consumer, DI, framework, reflection và plugin dựa trên hierarchy.
10. **“Một field `protected final` không có rủi ro.”** Tham chiếu final tới collection mutable vẫn có thể bị subclass thay đổi nội dung.
11. **“Composition tự làm thread-safe.”** Mutable collaborator hoặc I/O bên ngoài vẫn có rủi ro chia sẻ và cạnh tranh.
12. **“Dời code thì nên đổi luôn chính sách phí.”** Tách refactoring cấu trúc khỏi yêu cầu nghiệp vụ để kiểm chứng rõ.
13. **“Cùng gọi `Math.multiplyExact` là cùng trách nhiệm.”** Hai policy có thể cùng dùng công thức nhưng cần thay đổi độc lập.
14. **“Ít class hơn nghĩa là thiết kế tốt hơn.”** Một mô hình có nhiều class nhưng owner rõ có thể dễ bảo trì hơn hierarchy phức tạp.
15. **“Không thấy bug nên không cần xem coupling.”** Code smell có thể là rủi ro bảo trì chưa phát tác; cũng có thể không đáng refactor nếu không có lợi ích đủ rõ.
16. **“Mọi caller phải biết policy cụ thể.”** Thường nên chọn policy tại composition root, caller use case chỉ biết hợp đồng cần dùng.
17. **“Thêm policy mới không bao giờ cần sửa dữ liệu đầu vào.”** Biến thể thật có thể cần dữ liệu khác; khi ấy phải đánh giá lại hợp đồng thay vì thêm hàng loạt field tùy chọn trước.
18. **“Đọc được API công khai thì không có coupling.”** Một API quá rộng cho phép thao tác trạng thái chi tiết vẫn có thể tạo phụ thuộc không cần thiết.

## 23. Bài tập vận dụng

### Tình huống A — Giao nhanh kế thừa giao thường

```java
class StandardRate {
    protected long base = 20_000L;
    protected long perKg = 7_000L;

    long fee(long kg) {
        return base + kg * perKg;
    }
}

class ExpressRate extends StandardRate {
    ExpressRate() {
        base = 40_000L;
        perKg = 13_000L;
    }
}
```

**Câu hỏi:**

1. `ExpressRate` đang biết những chi tiết nào của `StandardRate`?
2. Có quan hệ is-a đủ rõ không, hay chỉ muốn dùng lại công thức?
3. Nếu StandardRate thêm một phí xử lý riêng, Express có thể bị ảnh hưởng thế nào?
4. Có thể thay bằng một hàm công thức thuần nhận `base/perKg` hoặc hai policy độc lập không?
5. Khi chuyển, cần test số học, tràn số và hợp đồng caller thế nào?

**Gợi ý:** đây là một ví dụ rút gọn; đừng bỏ qua rằng phép cộng/nhân thường khác `Math.addExact/multiplyExact` khi overflow.

### Tình huống B — Hook có hợp đồng rõ

Một framework báo cáo có `AbstractReportExporter.export()` được khai báo `final` và gọi `protected abstract encode()`. Các lớp con chỉ override `encode()` theo contract; không đọc mutable field của parent.

**Câu hỏi:**

1. Kế thừa có thể hợp lý vì sao?
2. Test contract nào nên chạy cho tất cả implementation?
3. Nếu framework cho phép hook `encode()` phụ thuộc một cache chưa khởi tạo, vấn đề nào xuất hiện?
4. Khi nào composition vẫn hữu ích dù giữ base class phục vụ framework?

### Tình huống C — Composition vẫn sửa nội bộ

Một `FastInvoiceService` có field `InvoiceCalculator calculator` nhưng khi tính phải gọi `calculator.setDiscountRate(...)`, `setTaxMode(...)`, `setCurrency(...)` rồi `calculate()`.

**Câu hỏi:**

1. Đây có thực sự giảm Inappropriate Intimacy chưa?
2. Nếu cùng calculator dùng cho hai request, rủi ro nào xuất hiện?
3. Có thể tạo value object như `InvoiceCalculationRequest` hoặc policy rõ hợp đồng không?
4. Đâu là nơi sở hữu quy tắc thuế và tỷ giá?
5. Khi nào nên giữ state của một transaction thay vì chuyển mọi thứ thành stateless?

### Tình huống D — Public inheritance API

Một thư viện đã phát hành `BaseParser` có `protected readToken()` và nhiều plugin của khách hàng kế thừa. Nhóm muốn xóa base class vì hierarchy dài.

**Câu hỏi:**

1. Vì sao chỉ sửa source code nội bộ có thể chưa đủ?
2. Những API/hook và behavior nào caller ngoài đang dựa vào?
3. Có thể thêm một API composition mới song song và deprecate API cũ như thế nào?
4. Khi nào một breaking change được phê duyệt mới cho phép bỏ quan hệ subtype?
5. Test tương thích cần bảo vệ điều gì ngoài kết quả parse?

### Tình huống E — Dữ liệu value object bị lộ qua alias

Một `ShippingBatch` có `private final List<Parcel> parcels` nhưng getter trả thẳng danh sách mutable; EXPRESS policy gọi `clear()` để bỏ các kiện không hỗ trợ trước khi tính.

**Câu hỏi:**

1. Vì sao chỉ đổi `extends` thành policy không đủ?
2. Ai có quyền loại kiện khỏi lô hàng, và hành vi đó có cần được xác nhận?
3. Snapshot hoặc command có tên nên được đặt ở đâu?
4. Nếu `Parcel` có field mutable, `List.copyOf` đã đủ an toàn chưa?
5. Test nào xác minh policy không thay đổi input của caller?

### Bài tập tổng hợp — Hồ sơ quyết định inheritance/composition

Hãy chọn một quan hệ kế thừa trong dự án giả định và lập bảng:

| Mục cần ghi | Câu hỏi bằng chứng |
| --- | --- |
| Lớp cha/lớp con | Quan hệ kiểu và trách nhiệm thật |
| Hợp đồng is-a | Có thay thế được theo caller không? |
| Quyền truy cập nội bộ | `protected` field/hook nào bị đọc hoặc sửa? |
| Trạng thái và bất biến | Ai được bảo vệ, lúc nào hợp lệ? |
| Chiều thay đổi | Biến thể nghiệp vụ thay đổi độc lập hay cùng nhau? |
| Caller và public API | Có framework, plugin, serialization, reflection không? |
| Hành vi cần giữ | Phí, lỗi, side effect, thời điểm tính và số học |
| Test | Biên, hồi quy, contract, tích hợp, concurrency nếu có |
| Phương án | Giữ kế thừa, cải thiện hook, trích helper, composition/policy |
| Chi phí | Số tầng, wiring, hiệu năng, tính tương thích |
| Phản chứng | Lý do chính đáng để giữ hierarchy |
| Điểm dừng | Owner rõ, coupling giảm, hành vi đúng, rủi ro hợp lý |

Đưa ra kết luận **GIỮ KẾ THỪA / CẢI THIỆN HỢP ĐỒNG MỞ RỘNG / CHUYỂN SANG COMPOSITION / CHƯA ĐỦ BẰNG CHỨNG**. Giải thích bằng **ít nhất một kịch bản thay đổi có thể kiểm chứng**, không chỉ một khẩu hiệu thiết kế.

## Ghi nhớ

**Kết hợp đối tượng thường giúp giảm Inappropriate Intimacy khi lớp con đang kế thừa chỉ để dùng lại mã và phải biết quá nhiều về field, hook hoặc thứ tự thao tác nội bộ của lớp cha.** Nhưng composition chỉ có ích nếu các collaborator trao đổi qua **hợp đồng rõ, trách nhiệm và bất biến được đóng gói**; thay `extends` bằng một field rồi tiếp tục sửa nội bộ không giải quyết vấn đề. Hãy kiểm chứng quan hệ **is-a/LSP**, dữ liệu thuộc owner nào, policy nào thay đổi độc lập, các caller và ranh giới tương thích trước khi chọn **giữ kế thừa, cải thiện hook, trích hàm chung hoặc chuyển sang composition**. Mục tiêu là **hành vi đúng, coupling dễ kiểm soát và khả năng thay đổi an toàn**, không phải xóa tất cả quan hệ kế thừa.
