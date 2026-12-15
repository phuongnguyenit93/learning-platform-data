# Phân biệt biến thể tương đương với khoảng trống kiểm thử thực sự

Mutation testing đánh giá sức mạnh của test suite bằng cách tạo những thay đổi nhỏ có chủ đích trong mã nguồn rồi chạy test để xem chúng có phát hiện được thay đổi hay không. Một biến thể bị test làm thất bại được gọi là *killed mutant*. Một biến thể vẫn qua toàn bộ test có thể là dấu hiệu test chưa kiểm tra đủ hành vi. Tuy nhiên, không phải mọi biến thể còn sống đều chứng minh có khoảng trống kiểm thử: đôi khi thay đổi đó không làm thay đổi hành vi quan sát được trong miền đầu vào hợp lệ. Trường hợp này được gọi là **biến thể tương đương** (*equivalent mutant*).

Phân biệt hai trường hợp rất quan trọng khi đánh giá test suite. Nếu coi biến thể tương đương là lỗi của test, nhóm có thể viết thêm test không mang lại giá trị hoặc cố kiểm tra chi tiết triển khai. Nếu gắn nhãn tương đương quá dễ dãi, nhóm có thể bỏ qua một lỗ hổng thật. Cần xem xét điều kiện đầu vào, miền dữ liệu, đường đi thực thi, trạng thái chương trình và kết quả mà caller quan sát được.

## 1. Mutation testing đang kiểm tra điều gì?

Mutation testing tạo một thay đổi nhỏ trong chương trình, chẳng hạn:

- Đổi `>=` thành `>` hoặc `<=` thành `<`.
- Đổi `+` thành `-`, `*` thành `/` hoặc thay hằng số.
- Đảo điều kiện `true`/`false`.
- Xóa một lời gọi phương thức hoặc một câu lệnh.
- Thay giá trị trả về bằng một giá trị khác.
- Thay điều kiện kiểm tra null hoặc ranh giới collection.

Sau đó công cụ biên dịch phiên bản đã biến đổi và chạy test suite. Mục tiêu là xem test có phát hiện một sai lệch có thể quan sát được hay không. Mutation testing không tự chứng minh chương trình đúng; nó giúp tìm test yếu, thiếu trường hợp biên hoặc assertion chưa đủ cụ thể.

Ví dụ, mã gốc:

```java
boolean eligible(int points) {
    return points >= 100;
}
```

Một mutant có thể đổi điều kiện thành:

```java
boolean eligible(int points) {
    return points > 100;
}
```

Hai chương trình khác nhau tại đúng giá trị `100`. Nếu test chỉ dùng `99` và `101`, cả hai phiên bản đều cho cùng kết quả trên các đầu vào đã kiểm tra. Mutant sống sót trong trường hợp này chỉ ra một khoảng trống thật: test chưa kiểm tra giá trị biên.

## 2. Các kết quả thường gặp của một mutant

Không nên chỉ chia kết quả thành “bị giết” và “còn sống”. Một công cụ mutation thường có nhiều trạng thái cần diễn giải:

| Kết quả | Ý nghĩa | Cách đánh giá |
|---|---|---|
| `KILLED` | Có test thất bại khi chạy mutant. | Xác định test đã phát hiện sai lệch liên quan hay chỉ thất bại do nguyên nhân không liên quan. |
| `SURVIVED` | Toàn bộ test vẫn xanh. | Điều tra xem hành vi có thể quan sát đã thay đổi nhưng chưa được kiểm tra hay mutant tương đương. |
| `NO_COVERAGE` | Không test nào chạy tới vị trí bị biến đổi. | Kiểm tra thiếu test cho đường đi hoặc nhánh đó; nếu mã không thể đạt tới thì cần xác minh tính không thể đạt. |
| `TIMED_OUT` | Mutant làm test vượt thời gian giới hạn. | Điều tra vòng lặp, deadlock hoặc timeout của hạ tầng; không tự động coi là mutant bị giết. |
| `NON_VIABLE` / `COMPILE_ERROR` | Phiên bản biến đổi không biên dịch hoặc không chạy được. | Xem đây là mutant không hợp lệ theo quy tắc công cụ, không phải bằng chứng test phát hiện lỗi runtime. |
| `RUN_ERROR` | Quá trình chạy test gặp lỗi môi trường hoặc lỗi công cụ. | Sửa vấn đề thực thi rồi đánh giá lại. |
| `EQUIVALENT` | Thay đổi không tạo khác biệt quan sát được trong miền và điều kiện đang xét. | Cần lập luận hoặc bằng chứng về tính tương đương; không chỉ dựa vào việc test hiện tại vẫn xanh. |

Tên trạng thái có thể khác giữa PIT, Stryker hoặc công cụ khác. Hãy dùng định nghĩa của phiên bản công cụ trong dự án và giữ riêng các mutant chưa được đánh giá chắc chắn.

## 3. Thế nào là một biến thể tương đương?

Hai chương trình được xem là tương đương đối với một hợp đồng khi chúng tạo ra cùng hành vi quan sát được với mọi đầu vào hợp lệ và trong mọi điều kiện được hợp đồng bao phủ. Với mutant, điều đó có nghĩa thay đổi mã không tạo khác biệt mà caller, hệ thống bên ngoài hoặc trạng thái được bảo vệ có thể quan sát.

Tính tương đương luôn phụ thuộc vào phạm vi:

- **Miền đầu vào:** đầu vào nào được coi là hợp lệ? Có ràng buộc kiểu, giá trị, quyền hoặc trạng thái không?
- **Ngữ cảnh thực thi:** phương thức được gọi trong trạng thái nào, với môi trường và phụ thuộc nào?
- **Hành vi quan sát:** kết quả trả về, exception, trạng thái lưu, message, log thuộc hợp đồng hoặc tác dụng phụ nào cần được giữ?
- **Mức tương đương:** hai đoạn mã có tương đương với mọi đầu vào theo đặc tả, hay chỉ tình cờ cho cùng kết quả trên fixture hiện tại?

Một mutant chỉ cho kết quả giống nhau với vài test hiện có chưa đủ để kết luận nó tương đương. Đó có thể chính là khoảng trống mà mutation testing muốn tìm ra.

## 4. Ví dụ biến thể tương đương do miền kiểu dữ liệu

Giả sử phương thức nhận `int` và kiểm tra số điểm không âm:

```java
boolean hasNonNegativePoints(int points) {
    return points >= 0;
}
```

Mutant có thể thay bằng:

```java
boolean hasNonNegativePoints(int points) {
    return points > -1;
}
```

Với kiểu số nguyên Java, không có giá trị nằm giữa `-1` và `0`. Do đó, hai điều kiện tương đương với mọi giá trị `int`: cả hai đều trả `false` cho số âm và `true` cho số không hoặc số dương.

Đây là một lập luận dựa trên miền kiểu dữ liệu, không phải chỉ dựa trên test hiện có. Nếu tham số đổi thành `BigDecimal`, hai điều kiện không còn tương đương vì có thể tồn tại giá trị `-0.5`:

```java
boolean hasNonNegativePoints(BigDecimal points) {
    return points.compareTo(BigDecimal.ZERO) >= 0;
}
```

Mutant `points.compareTo(BigDecimal.valueOf(-1)) > 0` sẽ trả `true` cho `-0.5`, trong khi mã gốc trả `false`. Vì vậy, khi đánh giá tương đương, phải nêu rõ kiểu dữ liệu và miền giá trị của hợp đồng.

## 5. Ví dụ biến thể tương đương do điều kiện tiền đề

Giả sử một hàm chỉ được gọi sau khi validator đã bảo đảm `quantity` luôn lớn hơn hoặc bằng 1:

```java
int totalItems(int quantity, int packageCount) {
    if (quantity < 1) {
        throw new IllegalArgumentException("quantity must be positive");
    }
    return quantity * packageCount;
}
```

Một mutant có thể thay phép kiểm tra thành `quantity <= 0`. Với miền đầu vào mà caller được phép đưa vào hàm, `quantity` đã được bảo đảm ít nhất là 1, nên hai nhánh từ chối không được kích hoạt. Tuy nhiên, có hai cách nhìn khác nhau:

- Nếu hợp đồng của chính `totalItems` cho phép mọi số nguyên và hàm phải tự từ chối `0`, thì mutant thay đổi hành vi tại `0` và không tương đương.
- Nếu hợp đồng nội bộ quy định rõ phương thức chỉ được gọi sau một invariant đã được bảo vệ, miền đầu vào của nó có thể chỉ gồm số nguyên dương. Khi đó, khác biệt ở giá trị ngoài miền không phải là khoảng trống test của hợp đồng đó.

Không nên dùng “caller hiện tại không gửi giá trị này” làm lý do tương đương nếu API công khai vẫn cho phép caller bất kỳ truyền giá trị đó. Điều kiện tiền đề phải thuộc hợp đồng được thực thi và được bảo vệ, không phải giả định ngầm.

## 6. Khoảng trống kiểm thử thực sự: thiếu giá trị biên

Xét quy tắc giảm giá:

```java
int discountPercent(int subtotal) {
    return subtotal >= 500_000 ? 10 : 0;
}
```

Nếu test hiện có chỉ kiểm tra:

```java
@Test
void appliesDiscountAboveThreshold() {
    assertEquals(0, service.discountPercent(400_000));
    assertEquals(10, service.discountPercent(600_000));
}
```

Mutant đổi `>=` thành `>` vẫn sống sót. Đây là khoảng trống kiểm thử thực sự vì giá trị `500_000` thuộc miền hợp lệ và hai phiên bản có kết quả khác nhau tại đó.

Test bổ sung:

```java
@Test
void appliesDiscountAtExactThreshold() {
    assertEquals(10, service.discountPercent(500_000));
}
```

Test mới giết mutant và diễn đạt trực tiếp quy tắc nghiệp vụ tại ngưỡng. Đây là một ví dụ tốt về cách mutation testing giúp cải thiện test suite.

## 7. Dùng mô hình Reachability–Infection–Propagation–Reveal

Một mutant chỉ bị test phát hiện khi nhiều điều kiện cùng xảy ra. Có thể dùng mô hình RIPR để điều tra:

1. **Reachability – Đường đi tới được:** test phải thực thi câu lệnh hoặc nhánh đã bị biến đổi.
2. **Infection – Tạo trạng thái khác:** tại vị trí đó, mutant phải làm trạng thái chương trình khác với bản gốc.
3. **Propagation – Sai khác lan tới đầu ra:** trạng thái khác phải ảnh hưởng tới kết quả hoặc tác dụng phụ có thể quan sát.
4. **Reveal – Test nhận ra sai khác:** assertion phải kiểm tra phần đầu ra hoặc trạng thái bị ảnh hưởng.

```mermaid
flowchart TD
    A[Test chạy] --> B{Đã tới mutant?}
    B -->|Chưa| C[NO_COVERAGE hoặc đường đi chưa được kiểm tra]
    B -->|Rồi| D{Mutant tạo trạng thái khác?}
    D -->|Không| E[Có thể tương đương trong ngữ cảnh này]
    D -->|Có| F{Sai khác lan tới đầu ra?}
    F -->|Không| G[Khác biệt bị che hoặc không ảnh hưởng hợp đồng]
    F -->|Có| H{Assertion kiểm tra đầu ra?}
    H -->|Không| I[Khoảng trống assertion]
    H -->|Có| J[KILLED]
```

RIPR giúp phân biệt nguyên nhân của mutant sống sót. `NO_COVERAGE` khác với test đã chạy qua mutant nhưng không có assertion phù hợp. Mutant tạo trạng thái nội bộ khác nhưng không lan tới đầu ra công khai có thể không cần test riêng nếu trạng thái đó không thuộc hợp đồng. Tuy nhiên, nếu trạng thái nội bộ có ảnh hưởng đến dữ liệu lưu hoặc tác dụng phụ sau đó, cần kiểm tra thêm ở tầng phù hợp.

## 8. Phân biệt mutant tương đương với mutant không được thực thi

Hai trường hợp này dễ bị nhầm:

- **Không được thực thi:** không test nào đi qua câu lệnh hoặc nhánh bị biến đổi. Công cụ có thể báo `NO_COVERAGE` hoặc mutant sống sót mà không có test chạm tới nó.
- **Được thực thi nhưng tương đương:** test có đi qua vị trí biến đổi, nhưng trong miền đầu vào và trạng thái đó, thay đổi không làm khác kết quả.

Ví dụ, một nhánh `if (amount < 0)` không được test nào đi qua có thể cho thấy thiếu test cho dữ liệu âm. Nếu hợp đồng cho phép giá trị âm và yêu cầu từ chối, đây là khoảng trống. Nếu kiểu dữ liệu hoặc validator bảo đảm giá trị không bao giờ âm tại ranh giới đang kiểm tra, cần xem lại trách nhiệm của validator và hợp đồng trước khi thêm test cho một trạng thái không thể xảy ra.

Đừng kết luận tương đương chỉ vì báo cáo coverage nói dòng đó đã được thực thi. Coverage chỉ xác nhận đường đi, không chứng minh assertion quan sát được sai khác. Cũng đừng kết luận thiếu test chỉ vì một mutant không bị giết; trước hết phải xem nó đã được thực thi chưa và có thể làm thay đổi hành vi hợp lệ hay không.

## 9. Khi mutant sống sót vì assertion quá yếu

Một test có thể thực thi đúng đường đi và mutant tạo ra kết quả khác, nhưng assertion vẫn không phát hiện:

```java
@Test
void calculatesDiscount() {
    int result = service.discountPercent(600_000);
    assertTrue(result >= 0);
}
```

Test này vẫn xanh nếu kết quả đổi từ 10 thành 5 hoặc 0. Nếu hợp đồng yêu cầu đúng 10%, assertion cần kiểm tra giá trị cụ thể:

```java
assertEquals(10, service.discountPercent(600_000));
```

Một assertion chỉ kiểm tra “không null”, “không âm” hoặc “không ném lỗi” thường chưa đủ nếu hành vi yêu cầu kết quả chính xác hơn. Khi mutant sống sót, hãy hỏi assertion có kiểm tra điều người dùng hoặc caller thực sự cần không.

Không nên tăng số assertion một cách máy móc. Mỗi assertion cần bảo vệ một điều kiện có ý nghĩa; assertion quá chi tiết về implementation có thể làm test mong manh mà không tăng bảo vệ nghiệp vụ.

## 10. Khi mutant tạo khác biệt nội bộ nhưng không thay đổi hành vi công khai

Giả sử một phương thức xây dựng chuỗi trung gian rồi trả về giá trị đã chuẩn hóa. Mutant có thể thay đổi cách viết chuỗi trung gian, nhưng kết quả sau bước chuẩn hóa vẫn giống nhau.

Nếu chuỗi trung gian là biến cục bộ, không được lưu, không được log theo hợp đồng và không được quan sát bởi caller, test không cần khóa cách tạo nó. Viết test để giết mutant có thể buộc code giữ nguyên một chi tiết triển khai không cần thiết.

Ngược lại, nếu chuỗi trung gian được gửi sang hệ thống ngoài, ghi vào audit log bắt buộc hoặc lưu trong database để xử lý sau, nó có thể là một tác dụng phụ có ý nghĩa. Khi đó, phải đánh giá theo hợp đồng của ranh giới đó, không thể gọi là “nội bộ” chỉ vì biến được tạo trong một class.

Hãy xác định ranh giới quan sát bằng câu hỏi: ai có thể đọc hoặc dựa vào giá trị này, và hợp đồng nào bảo vệ nó? Điều đó giúp tránh test quá sâu vào cấu trúc triển khai.

## 11. Khi mutant sống sót do test fixture không kích hoạt sai khác

Một mutant có thể không tương đương, nhưng fixture hiện tại không tạo điều kiện để nó biểu lộ. Ví dụ:

```java
int calculateFee(int quantity, int unitFee) {
    return quantity * unitFee;
}
```

Mutant thay `*` bằng `+` có thể cho cùng kết quả khi `quantity = 1` và `unitFee = 10`: cả hai đều trả 10. Nếu mọi test chỉ dùng số lượng 1, mutant sống sót dù hai phép toán khác nhau trên miền hợp lệ khác.

Hãy thêm fixture làm sai khác xuất hiện:

```java
@Test
void multipliesUnitFeeByQuantity() {
    assertEquals(30, service.calculateFee(3, 10));
}
```

Test này kiểm tra một trường hợp đại diện có khả năng phân biệt phép nhân và phép cộng. Không cần tạo hàng chục fixture tương tự nếu một ví dụ đủ chứng minh quy tắc; nhưng cần thêm trường hợp biên nếu hợp đồng có quy tắc riêng cho số 0, số âm hoặc giới hạn.

## 12. Mutant tương đương có thể phụ thuộc vào điều kiện môi trường

Một thay đổi có thể cho cùng kết quả trên một hệ điều hành hoặc cấu hình nhưng khác ở môi trường khác. Ví dụ, so sánh đường dẫn phân biệt chữ hoa chữ thường có thể có hành vi khác tùy filesystem. Một mutant bị xem là tương đương trên máy phát triển chưa chắc tương đương trong toàn bộ môi trường được hỗ trợ.

Khi đánh giá, xem xét:

- Phiên bản Java và thư viện.
- Hệ điều hành và filesystem.
- Locale, timezone và encoding.
- Cấu hình feature flag.
- Database và collation.
- Kiểu dữ liệu, precision và quy tắc làm tròn.
- Cấu hình concurrency và thứ tự xử lý.

Nếu sản phẩm hỗ trợ nhiều môi trường, miền tương đương phải bao gồm các môi trường đó hoặc ghi rõ giới hạn. Không dùng cấu hình local làm đại diện mặc định cho mọi nơi triển khai.

## 13. Mutant timeout hoặc làm test treo không tự động là mutant bị giết

Một mutant có thể khiến vòng lặp không kết thúc hoặc làm test vượt timeout. Kết quả này cần được xem xét riêng:

- Nếu mutant tạo vòng lặp vô hạn trong khi mã gốc kết thúc, timeout có thể là bằng chứng test phát hiện lỗi hiệu năng hoặc kết thúc.
- Nếu test vốn đã chạy gần sát timeout, mutant có thể bị báo timeout do tải CI hoặc nhiễu môi trường.
- Nếu công cụ timeout khi khởi động JVM hoặc chạy setup, chưa có bằng chứng mutant làm thay đổi hành vi được kiểm tra.

Hãy phân biệt timeout của test, timeout của từng mutant và timeout của toàn bộ tiến trình mutation. Đặt giới hạn hợp lý, xem log và tái chạy trong điều kiện ổn định. Không tính mọi timeout là `KILLED` nếu công cụ không chứng minh test thất bại do hành vi mutant.

## 14. Mutant không biên dịch không chứng minh test suite mạnh

Một số phép biến đổi có thể tạo mã không hợp lệ trong ngữ cảnh cụ thể, ví dụ thay biểu thức bằng kiểu dữ liệu không tương thích. Test không có cơ hội chạy nên không thể được coi là đã phát hiện lỗi hành vi.

Các mutant `NON_VIABLE` hoặc `COMPILE_ERROR` thường bị loại khỏi mẫu số của mutation score theo quy tắc công cụ. Hãy kiểm tra báo cáo để hiểu mutant nào được tính và mutant nào bị loại. Không so sánh mutation score giữa hai dự án nếu cấu hình operator, loại mutant và quy tắc loại trừ khác nhau.

## 15. Cách điều tra một mutant sống sót

Với mỗi mutant `SURVIVED`, thực hiện lần lượt:

1. Đọc vị trí và phép biến đổi cụ thể mà công cụ tạo ra.
2. Xem test nào có thực thi vị trí đó; nếu không có, điều tra `NO_COVERAGE` hoặc đường đi chưa được kích hoạt.
3. Xác định đầu vào hợp lệ và điều kiện tiền đề của hợp đồng.
4. So sánh hành vi bản gốc và mutant với các đầu vào thuộc miền đó.
5. Tìm đầu vào nhỏ nhất làm hai phiên bản cho kết quả khác nhau.
6. Kiểm tra sai khác có lan tới kết quả, trạng thái lưu hoặc tác dụng phụ thuộc hợp đồng không.
7. Nếu có sai khác quan sát được, bổ sung test thể hiện hành vi bị bỏ sót.
8. Nếu không có sai khác trong toàn miền hợp lệ, ghi lại lập luận tương đương và bằng chứng.
9. Nếu chưa đủ thông tin, giữ trạng thái chưa kết luận thay vì ép thành equivalent.

Quy trình này tránh hai phản ứng cực đoan: thêm test cho mọi mutant sống sót hoặc đánh dấu tất cả mutant khó xử lý là tương đương.

## 16. Dùng bảng phân loại để review mutant

Một bảng nhỏ giúp nhóm đưa ra quyết định nhất quán:

| Mutant | Có được thực thi? | Có thể tạo khác biệt hợp lệ? | Có được test quan sát? | Kết luận |
|---|---|---|---|---|
| `>= 100` thành `> 100` | Có | Có tại 100 | Chưa, fixture chỉ có 99 và 101 | Khoảng trống test biên. |
| `>= 0` thành `> -1` với `int` | Có | Không trong miền `int` | Không khác biệt | Tương đương nếu hợp đồng dùng số nguyên. |
| `*` thành `+`, fixture luôn có quantity 1 | Có | Có khi quantity khác 1 | Fixture không làm lộ sai khác | Khoảng trống dữ liệu test. |
| Bỏ nhánh xử lý lỗi không được gọi | Không | Có nếu đầu vào lỗi hợp lệ | Không | Khoảng trống đường đi hoặc hợp đồng cần xem lại. |
| Thay biến cục bộ không ảnh hưởng output | Có | Không quan sát được theo hợp đồng | Không | Có thể tương đương ở ranh giới công khai. |
| Mutant không biên dịch | Không chạy được | Chưa đánh giá | Không | Không hợp lệ, không tính như killed. |

Ghi chú kết luận nên có lý do, miền đầu vào và hợp đồng liên quan. Điều đó giúp người review sau này hiểu vì sao mutant được loại trừ và tránh phải điều tra lại.

## 17. Ghi nhận quyết định equivalent mutant

Không cần lưu một bài luận cho mọi mutant, nhưng với mutant trong logic quan trọng, nên ghi ngắn gọn:

- File, phương thức và operator đã biến đổi.
- Mutant ID hoặc vị trí do công cụ cung cấp.
- Miền đầu vào và tiền đề đang xét.
- Lý do hai phiên bản cho cùng hành vi.
- Test hoặc invariant hiện có hỗ trợ lập luận.
- Người review và phiên bản mã/công cụ nếu quy trình yêu cầu.

Ví dụ ghi nhận:

```text
Mutant: points >= 0 -> points > -1
Scope: tham số Java int; hợp đồng nhận mọi giá trị int.
Reason: không tồn tại giá trị int trong khoảng (-1, 0).
Evidence: hai biểu thức cho cùng kết quả với toàn bộ miền int.
Decision: equivalent; không thêm test riêng.
```

Ghi nhận giúp quyết định có thể xem lại khi kiểu dữ liệu hoặc hợp đồng thay đổi. Nếu sau này tham số chuyển từ `int` sang `BigDecimal`, lập luận cũ không còn áp dụng.

## 18. Không dùng equivalent mutant để làm đẹp mutation score

Mutation score hữu ích nhưng có thể bị thao túng nếu nhóm gắn nhãn equivalent tùy tiện. Một score cao sau khi loại nhiều mutant chưa được điều tra không chứng minh suite mạnh.

Các nguyên tắc:

- Chỉ loại mutant khi có lập luận dựa trên ngữ nghĩa hoặc miền đầu vào.
- Giữ `SURVIVED`, `NO_COVERAGE`, `TIMED_OUT` và `RUN_ERROR` riêng biệt khi chưa kết luận.
- Dùng cùng cấu hình mutation khi so sánh theo thời gian.
- Ghi rõ operator và loại mã được phân tích.
- Không đặt mục tiêu mutation score như KPI cá nhân.
- Review độc lập các mutant bị loại trong module rủi ro cao.

Một công thức thường gặp là:

\[
\text{Mutation Score} = \frac{\text{Killed}}{\text{Valid Mutants} - \text{Equivalent Mutants}} \times 100\%
\]

Định nghĩa chính xác phụ thuộc công cụ và cách dự án xử lý timeout, mutant không hợp lệ hoặc không có coverage. Hãy dùng công thức do công cụ báo cáo và công bố quy tắc loại trừ; không tự so sánh phần trăm giữa những cấu hình khác nhau.

## 19. Chọn test bổ sung theo rủi ro, không theo mutant một cách máy móc

Không phải mọi mutant đều có giá trị nghiệp vụ ngang nhau. Một mutant trong phép tính tiền, kiểm tra quyền hoặc điều phối giao dịch có thể đáng ưu tiên hơn mutant trong một helper định dạng nội bộ.

Khi quyết định thêm test, xem xét:

- Hành vi có thuộc hợp đồng công khai hoặc invariant quan trọng không?
- Sai khác có thể gây mất tiền, lộ dữ liệu, mất dữ liệu hoặc ngừng dịch vụ không?
- Đầu vào làm lộ mutant có nằm trong miền hợp lệ không?
- Test mới có thể viết ở tầng thấp với phản hồi nhanh không?
- Có cần integration test để chứng minh database, transaction hoặc provider không?
- Test có bổ sung một hành vi mới hay chỉ lặp lại assertion đã có?

Nếu mutant sống sót ở logic thuần, thường một unit test tại giá trị phân biệt là đủ. Nếu khác biệt nằm ở transaction hoặc message acknowledgment, cần test tích hợp có thể quan sát tác dụng phụ thực. Nếu mutant tương đương ở miền hợp lệ, không cần tạo test chỉ để ép công cụ báo `KILLED`.

## 20. Kết hợp mutation testing với TDD

Trong TDD, test đầu tiên được viết từ hành vi mong muốn, không phải từ danh sách mutant. Mutation testing có thể được dùng sau đó để đánh giá test có thực sự bảo vệ quy tắc hay không.

Một vòng thực hành:

1. Xác định hành vi và miền đầu vào theo hợp đồng.
2. Viết test Red cho trường hợp thường gặp và biên có ý nghĩa.
3. Viết mã tối thiểu để test Green.
4. Refactor và giữ test xanh.
5. Chạy mutation testing trên module hoặc vùng rủi ro cao.
6. Điều tra mutant sống sót bằng RIPR và miền đầu vào.
7. Thêm test khi phát hiện khác biệt hợp lệ chưa được quan sát.
8. Ghi nhận mutant tương đương với lập luận rõ ràng.
9. Chạy lại suite và mutation trên cùng cấu hình để xác nhận.

```mermaid
flowchart TD
    A[Định nghĩa hành vi và miền hợp lệ] --> B[Viết test Red]
    B --> C[Triển khai Green]
    C --> D[Refactor]
    D --> E[Chạy mutation testing]
    E --> F{Mutant sống sót?}
    F -->|Không| G[Review các mutant bị kill]
    F -->|Có| H[Kiểm tra reachability và sai khác]
    H --> I{Khác biệt quan sát được trong miền hợp lệ?}
    I -->|Có| J[Khoảng trống test: thêm test]
    I -->|Không| K[Ghi nhận equivalent với bằng chứng]
    J --> B
    K --> L[Chạy lại test và mutation]
    G --> L
```

Mutation testing là vòng đánh giá chất lượng test sau khi đã có test và implementation. Nó bổ sung cho Red–Green–Refactor, không thay thế việc hiểu yêu cầu và viết ví dụ nghiệp vụ.

## 21. Những kết luận sai thường gặp

- **“Mutant sống sót thì chắc chắn thiếu test.”** Có thể mutant tương đương hoặc không có đường đi hợp lệ để tạo sai khác.
- **“Test hiện tại đều xanh nên mutant tương đương.”** Test có thể không thực thi nhánh hoặc không assert đầu ra.
- **“Dòng mã đã được coverage nên mutant phải bị kill.”** Coverage không bảo đảm sai khác lan tới assertion.
- **“Mutant không biên dịch đã bị test phát hiện.”** Test không chạy được mutant đó.
- **“Timeout luôn là killed.”** Timeout có thể do môi trường hoặc giới hạn công cụ.
- **“Có thể bỏ qua mutant vì caller hiện tại không gửi giá trị đó.”** API vẫn có thể cho phép caller khác gửi giá trị đó.
- **“Tăng test count sẽ làm suite mạnh hơn.”** Test trùng hoặc fixture không phân biệt mutant không tăng khả năng phát hiện.
- **“Có thể xóa mọi mutant tương đương khỏi báo cáo.”** Cần giữ dấu vết và lý do để review quyết định.
- **“Mutation score cao chứng minh không còn bug.”** Mutant chỉ đại diện cho một tập thay đổi nhỏ do operator tạo ra.

## 22. Checklist phân biệt equivalent mutant và khoảng trống test

Khi một mutant sống sót, hãy kiểm tra:

- [ ] Đã đọc đúng phép biến đổi và trạng thái do công cụ báo chưa?
- [ ] Mutant có biên dịch và test có chạy đến vị trí biến đổi không?
- [ ] Đã xác định miền đầu vào hợp lệ và các tiền đề của hợp đồng chưa?
- [ ] Có đầu vào hợp lệ nào khiến bản gốc và mutant cho kết quả khác không?
- [ ] Sai khác có lan tới giá trị trả về, trạng thái lưu hoặc tác dụng phụ thuộc hợp đồng không?
- [ ] Assertion hiện có có kiểm tra phần kết quả bị ảnh hưởng không?
- [ ] Nếu thiếu test, đã chọn ví dụ nhỏ nhất làm lộ sai khác chưa?
- [ ] Nếu kết luận tương đương, có lập luận dựa trên ngữ nghĩa thay vì chỉ dựa vào test hiện tại không?
- [ ] Đã xem xét môi trường, kiểu dữ liệu, precision và trạng thái thực thi chưa?
- [ ] Quyết định loại trừ có được ghi nhận để xem lại khi hợp đồng thay đổi không?
- [ ] Mutation score có giữ rõ quy tắc tính và các mutant bị loại không?

Một mutant sống sót là tín hiệu cần điều tra, không phải kết luận tự động rằng test suite yếu. Nếu thay đổi tạo ra khác biệt quan sát được trong miền đầu vào hợp lệ mà test chưa kiểm tra, đó là khoảng trống kiểm thử thực sự. Nếu hai phiên bản tương đương theo hợp đồng và ngữ nghĩa của miền dữ liệu, không cần viết test chỉ để làm mutant biến mất. Khi kết hợp phân tích RIPR, hiểu rõ tiền đề, assertion theo hành vi và ghi nhận quyết định tương đương, nhóm có thể dùng mutation testing để cải thiện test suite mà không làm nó phình to hoặc khóa chặt chi tiết triển khai.
