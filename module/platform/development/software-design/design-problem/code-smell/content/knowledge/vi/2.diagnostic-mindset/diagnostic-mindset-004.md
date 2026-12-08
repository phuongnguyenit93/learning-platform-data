# Thu thập bằng chứng từ mã, kiểm thử và lịch sử thay đổi

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Biến nhận xét mơ hồ như “hàm này quá dài” thành **giả thuyết có thể kiểm chứng** về trách nhiệm và chi phí thay đổi.
- Thu thập bằng chứng từ **mã nguồn, caller, phụ thuộc, test và lịch sử Git** để đánh giá các code smell phổ biến.
- Phân biệt **smell**, **bug đã được chứng minh** và **mẫu mã hợp lý theo ngữ cảnh**.
- Đọc chỉ số như độ dài, độ phức tạp, độ lặp và tần suất thay đổi mà không áp dụng ngưỡng máy móc.
- Ghi lại kết luận, độ tin cậy và hướng refactoring tương xứng với bằng chứng.

## 1. Tư duy chẩn đoán: từ cảm giác đến bằng chứng

**Code smell** là một dấu hiệu trong cấu trúc mã làm ta nghi ngờ việc hiểu, kiểm thử hoặc thay đổi hệ thống sẽ trở nên khó khăn. Smell không tự động đồng nghĩa với bug: một đoạn mã có thể chạy đúng hôm nay nhưng dễ phát sinh lỗi khi yêu cầu ngày mai thay đổi.

Chẳng hạn, thấy một phương thức 150 dòng chưa đủ để kết luận đó là **Long Method cần sửa**. Ta cần biết phương thức có bao nhiêu trách nhiệm, các trách nhiệm thay đổi độc lập không, người đọc có phải theo dõi nhiều trạng thái không, và test có phải khởi tạo các hệ thống không liên quan để kiểm tra một quy tắc nhỏ không.

Tương tự, hai đoạn mã giống nhau có thể là **Duplicate Code** đáng xử lý nếu chúng thể hiện cùng một quy tắc nghiệp vụ, nhưng cũng có thể là hai quy tắc độc lập tình cờ có công thức giống nhau.

Một kết luận chẩn đoán hữu ích luôn trả lời:

1. **Quan sát:** dấu hiệu cụ thể nằm ở đâu, tại dòng/đối tượng/luồng nào?
2. **Giả thuyết:** thiết kế nào có thể đang gây rủi ro gì?
3. **Kiểm chứng:** bằng chứng nào ủng hộ, bằng chứng nào phản bác giả thuyết?
4. **Tác động:** khi có thay đổi thực tế, nhóm mất công hoặc dễ mắc lỗi ở bước nào?
5. **Quyết định:** nên refactor, viết thêm test, theo dõi tiếp hay giữ nguyên có chủ đích?

Có thể xem ba nguồn bằng chứng là các góc nhìn bổ sung:

```mermaid
flowchart TB
    Q["Giả thuyết về code smell"] --> C["Mã nguồn: cấu trúc và trách nhiệm"]
    Q --> T["Kiểm thử: hành vi và mức bảo vệ"]
    Q --> H["Lịch sử thay đổi: chi phí sửa thực tế"]
    C --> V["Đối chiếu ngữ cảnh nghiệp vụ"]
    T --> V
    H --> V
    V --> D{"Bằng chứng có đủ? "}
    D -->|Có| R["Chọn hành động và phạm vi phù hợp"]
    D -->|Chưa| E["Thu thập thêm bằng chứng"]
```

Đây là quá trình **đánh giá rủi ro của thiết kế**, không phải cuộc thi phát hiện nhiều cảnh báo nhất.

## 2. Bắt đầu từ một giả thuyết có thể kiểm tra

Hãy dùng cấu trúc sau để tránh nhận xét chủ quan:

> **Tôi nghi ngờ [điểm mã] có [code smell] vì [quan sát]. Nếu đúng, khi [tình huống thay đổi] xảy ra, chúng ta sẽ phải [hệ quả có thể kiểm chứng]. Tôi sẽ đối chiếu [mã, test, commit] và kiểm tra [phản ví dụ].**

Ví dụ:

> Tôi nghi ngờ quy tắc phí vận chuyển bị lặp trong `CheckoutPricing` và `InvoicePricing`. Khi ngưỡng miễn phí vận chuyển đổi, có khả năng phải cập nhật hai nơi; bỏ sót một nơi sẽ khiến tổng tiền checkout khác hóa đơn. Tôi sẽ tìm tất cả nơi tính phí, so test ở ranh giới và kiểm tra các lần sửa chính sách trước đây.

Cách phát biểu này tốt hơn “code trùng, phải tách ngay” vì nêu rõ **đối tượng, nguy cơ và cách xác minh**.

### Quy định phạm vi điều tra

Trước khi tìm kiếm, xác định câu hỏi nghiệp vụ và phạm vi kỹ thuật:

- Quy tắc nào đang được kiểm tra? Ví dụ: *đơn đạt ngưỡng được miễn phí vận chuyển*.
- Đầu vào và đầu ra nào có ý nghĩa? *Tổng trước hay sau giảm giá? Áp dụng cho khu vực nào?*
- Những luồng nào dùng kết quả? *Checkout, hóa đơn, email, API, tác vụ nền?*
- Ranh giới cần giữ? *Giá trị tiền đã chốt khi đặt hàng có được tính lại sau này không?*

Nếu chưa xác nhận phạm vi nghiệp vụ, tìm được hai công thức giống nhau **chưa chứng minh** chúng nên có chung một nơi sở hữu.

## 3. Thu thập bằng chứng từ mã nguồn

### 3.1. Tìm **nơi định nghĩa**, **nơi sử dụng** và **nơi có quyền quyết định**

Không chỉ đọc phương thức có cảnh báo; hãy xem những caller gọi nó, dữ liệu đi qua nó và thành phần nào thực sự chịu trách nhiệm cho quy tắc.

Với một công thức tính phí, điều tra thường gồm:

1. **Nơi tính toán:** tìm tên hàm, hằng số, biểu thức điều kiện hoặc các biến thể công thức.
2. **Nơi gọi:** xem luồng nào dùng kết quả, kết quả được trả về hay tính lại.
3. **Nơi sở hữu dữ liệu:** phương thức dùng dữ liệu nội bộ hay chủ yếu lấy dữ liệu từ lớp khác?
4. **Tác dụng phụ:** phương thức có gọi mạng, truy vấn cơ sở dữ liệu, ghi log nghiệp vụ hoặc gửi thông báo không?
5. **Biên kiến trúc:** đối tượng đang là domain entity, DTO, adapter, controller hay lớp điều phối?

Ví dụ lệnh khảo sát trong **một dự án có thư mục `src`** (đổi đường dẫn và từ khóa theo dự án thực tế):

```bash
# Tìm cách gọi cùng một nghiệp vụ và các ngưỡng viết trực tiếp.
rg -n 'shippingFee|calculateShipping|500_000|500000' src

# Tìm nơi khai báo lớp/phương thức liên quan.
rg -n 'class (CheckoutPricing|InvoicePricing)|shippingFee\(' src

# Sau khi xác định một file cụ thể, đọc caller và các test liên quan.
```

Các lệnh trên chỉ minh họa **cách thu thập**, không phải bằng chứng đã quan sát ở một repository cụ thể. Tìm kiếm theo chuỗi là điểm khởi đầu: chính sách có thể viết dưới tên khác, nằm trong cấu hình, truy vấn SQL hoặc một service bên ngoài.

### 3.2. Ghi nhận cấu trúc có liên quan đến smell

| Smell nghi ngờ | Bằng chứng cần tìm trong mã | Điều cần hỏi thêm |
| --- | --- | --- |
| **Long Method** | Một phương thức gồm nhiều bước có thể đặt tên riêng; nhiều biến sống xuyên các nhánh; tính toán trộn I/O và cập nhật trạng thái | Đây là một thuật toán thống nhất hay nhiều trách nhiệm độc lập? |
| **Large Class** | Các cụm phương thức ít dùng chung dữ liệu; nhiều loại phụ thuộc; lớp thay đổi vì nghiệp vụ không liên quan | Lớp này là thành phần “ôm việc” hay một facade/điều phối có chủ đích? |
| **Duplicate Code** | Hai nơi cài đặt cùng công thức, điều kiện hoặc chuỗi xử lý; khác tên biến nhưng cùng ý nghĩa | Hai nơi có cùng quy tắc và cùng lý do thay đổi không? |
| **Feature Envy** | Phương thức liên tục lấy trường từ đối tượng khác để xử lý quy tắc của đối tượng đó | Hành vi thuộc về đối tượng nào? Có phá ranh giới tầng nếu chuyển không? |
| **Shotgun Surgery** | Một quy tắc hoặc quyết định bị phân tán giữa nhiều file/lớp | Việc đổi nhiều file là do phân tán trách nhiệm hay do cần cập nhật các tầng hợp lệ? |

Tập trung vào **đường đi của thay đổi**: nếu một yêu cầu nhỏ xuất hiện, lập trình viên phải tìm và sửa gì? Việc này cho thấy rủi ro bảo trì rõ hơn số dòng đơn lẻ.

### 3.3. Các chỉ số là tín hiệu để ưu tiên đọc

| Chỉ số | Có thể gợi ý | Không tự chứng minh |
| --- | --- | --- |
| Lines of Code (LOC), độ dài phương thức/lớp | Phần mã lớn cần xem xét cấu trúc | “Nhiều dòng = thiết kế xấu” |
| Cyclomatic complexity, độ lồng nhánh | Nhiều đường đi cần kiểm chứng | Mọi nhánh đều thừa hoặc có thể đơn giản hóa |
| Coupling, số phụ thuộc | Thành phần bị ảnh hưởng bởi nhiều nơi | Mọi lớp điều phối đều sai thiết kế |
| Duplicate block/clone detection | Các đoạn giống nhau về cú pháp | Các đoạn có cùng trách nhiệm nghiệp vụ |
| Fan-out, số nơi gọi hoặc bị gọi | Mức lan truyền thay đổi có thể lớn | Một nơi dùng phổ biến bắt buộc phải tách |
| Kích thước và phạm vi diff | Thay đổi có thể tác động nhiều thành phần | Mọi thay đổi qua nhiều file là Shotgun Surgery |

Không tồn tại một ngưỡng chung cho mọi kiến trúc, ngôn ngữ hoặc loại file. Với mỗi số đo, cần giữ thông tin **đường dẫn, phiên bản, mục đích thành phần, lý do so sánh**.

## 4. Thu thập bằng chứng từ kiểm thử

Mã nguồn cho biết *cấu trúc hiện tại*; test cho biết ta có thể **quan sát và bảo vệ hành vi** đến mức nào. Test còn giúp biến một nguy cơ thiết kế thành tình huống có thể lặp lại.

### 4.1. Xác định hành vi hiện tại và hành vi đúng theo yêu cầu

Trước khi chạy hoặc viết test, phân biệt:

- **Hành vi hiện tại:** hệ thống đang làm gì ở phiên bản này?
- **Hành vi theo đặc tả:** chủ sản phẩm/nghiệp vụ mong muốn điều gì?
- **Mức bảo vệ của test:** test nào thực sự kiểm tra điều đó, và assertion có đủ mạnh không?

Nếu thiếu đặc tả đáng tin cậy, **characterization test** có thể ghi nhận hành vi hiện tại để giảm nguy cơ đổi nhầm khi refactor. Nhưng characterization test **không chứng minh hành vi hiện tại là đúng**: một bug cũng có thể được test “đóng băng” nhầm.

### 4.2. Chọn test theo lớp rủi ro

| Kiểu kiểm thử | Bằng chứng cung cấp | Điều có thể bỏ sót |
| --- | --- | --- |
| **Unit test** của một quy tắc | Kết quả với dữ liệu điển hình và các trường hợp biên | Tích hợp giữa các thành phần |
| **Integration test** | Dữ liệu đi qua service, DB, API hoặc adapter có nhất quán không | Các nhánh nghiệp vụ chưa được bao phủ |
| **End-to-end / acceptance test** | Người dùng nhận được kết quả mong đợi qua luồng hoàn chỉnh | Nguyên nhân lỗi có thể khó định vị; test có thể chậm |
| **Characterization test** | Hành vi quan sát được trước khi sửa cấu trúc | Không tự phân biệt bug với hành vi đúng |
| **Mutation testing** (khi phù hợp) | Assertion có bắt được một số thay đổi cố ý trong logic không | Không thay thế kiểm chứng nghiệp vụ hoặc mọi loại lỗi |

**Coverage chỉ cho biết phần nào của mã được thực thi**, không tự nói rằng kết quả được kiểm tra đúng. Một test chạy qua hàm nhưng không assert tổng tiền sẽ ít giá trị đối với nghi vấn tính sai phí.

Khi test thất bại, lưu **dữ liệu đầu vào, kết quả mong đợi, kết quả thực tế, môi trường chạy và mã phiên bản**. Đừng dùng một test chập chờn làm bằng chứng kết luận nếu chưa xác định tính ổn định và nguyên nhân.

### 4.3. Tập trung vào biên và tính nhất quán giữa các luồng

Với chính sách minh họa “miễn phí vận chuyển nếu tổng đơn hàng **từ 500.000đ trở lên**; còn lại phí 30.000đ”, một bảng test ban đầu là:

| Tổng đơn hàng giả định | Phí mong đợi | Mục đích |
| ---: | ---: | --- |
| 0đ | 30.000đ | Trường hợp nhỏ nhất trong phạm vi hợp lệ đã chọn |
| 499.999đ | 30.000đ | Sát dưới ngưỡng |
| 500.000đ | 0đ | **Đúng ngưỡng**, dễ sai toán tử `>` / `>=` |
| 500.001đ | 0đ | Sát trên ngưỡng |
| 700.000đ | 0đ | Đơn trên ngưỡng |

Đây là **giả định dùng để học**. Ở hệ thống thật, phải xác nhận giá trị đầu vào là trước/sau khuyến mãi, chính sách theo vùng, hoàn phí, tiền tệ, thời điểm chốt đơn và quy tắc làm tròn trước khi cố định expected value.

## 5. Thu thập bằng chứng từ lịch sử thay đổi

Mã cho thấy *tình trạng hiện tại*; Git giúp quan sát *đường đi mà các thay đổi đã diễn ra*. Lịch sử có thể hỗ trợ phát hiện nơi hay sửa, các file thường cùng thay đổi và sự xuất hiện của logic trùng.

### 5.1. Các truy vấn Git chỉ đọc để điều tra

Sau khi đã xác định file hoặc thư mục liên quan, dùng những lệnh sau như công cụ khảo sát:

```bash
# Các commit từng chạm vào khu vực liên quan.
git log --oneline -- src/main/java

# Quan sát tên file cùng xuất hiện trong mỗi commit.
git log --name-only --format='%h %s' -- src/main/java

# Kiểm tra phạm vi và nội dung một commit cụ thể.
git show --stat <commit>
git show <commit> -- src/main/java

# Xem lịch sử một file cụ thể.
git log --follow --oneline -- src/main/java/example/CheckoutPricing.java

# Tìm commit gần nhất ghi lại nội dung một khoảng dòng.
git blame -L 10,30 -- src/main/java/example/CheckoutPricing.java
```

Cần thay `<commit>` và các đường dẫn ví dụ bằng giá trị thực. `git blame` cho biết lần cuối dòng được sửa trong lịch sử có thể truy cập, **không chỉ ra chắc chắn ai gây lỗi**. `git log` có thể thiếu ngữ cảnh nếu dự án squash commit, đổi tên file, cherry-pick hoặc tạo mã từ công cụ.

### 5.2. Tìm bằng chứng về thay đổi lặp lại

Đặt một câu hỏi cụ thể, ví dụ: *trong bốn lần gần nhất chỉnh chính sách phí vận chuyển, có bao nhiêu lần phải sửa cả checkout và hóa đơn?*

Ghi theo **những thay đổi nghiệp vụ thực sự liên quan**:

| Lần thay đổi (minh họa) | Yêu cầu | File liên quan | Quan sát |
| --- | --- | --- | --- |
| A | Thêm ngưỡng miễn phí | CheckoutPricing, InvoicePricing | Cả hai nơi cùng cài đặt quy tắc |
| B | Đổi mức phí cố định | CheckoutPricing, InvoicePricing | Hai nơi cùng đổi một giá trị |
| C | Thêm ngoại lệ theo vùng | CheckoutPricing, InvoicePricing, ShippingConfig | Một quy tắc cần cập nhật ở nhiều nơi |
| D | Thay kiểu hiển thị hóa đơn | InvoiceView | Thay đổi giao diện độc lập; không thuộc chính sách |

**Bảng chỉ là dữ liệu giả định để học**, không phải lịch sử của repository. Trong ba thay đổi chính sách A–C, hai nơi cùng xuất hiện ba lần; điều này **ủng hộ** nghi vấn thay đổi phân tán nhưng chưa đủ để tự quyết định refactoring.

Có thể dùng chỉ số mô tả:

```text
Tỷ lệ cùng thay đổi trong phạm vi điều tra
  = Số lần hai file cùng đổi vì một quy tắc
    / Tổng số lần thay đổi quy tắc được xem xét

Ví dụ minh họa: 3 / 3 = 100%
```

Tỷ lệ này không phải thước đo chất lượng tuyệt đối. Mẫu ba lần quá nhỏ; nhóm file có thể cùng thay đổi vì version API, schema, migration và test hợp lệ. Hãy xem nội dung diff và lý do commit thay vì chỉ đếm tên file.

### 5.3. Đọc lịch sử mà không nhầm tương quan với nguyên nhân

- **File thường đổi (churn cao):** đáng ưu tiên xem nếu rủi ro nghiệp vụ lớn, nhưng có thể đơn giản là khu vực đang phát triển tích cực.
- **Các file thường cùng đổi (co-change):** là đầu mối cho **Shotgun Surgery**, nhưng việc cập nhật API và test cùng nhau là hoàn toàn hợp lý.
- **Nhiều lần sửa bug trong cùng logic:** có thể cho thấy đường đi khó hiểu hoặc thiếu test, nhưng cần đọc nguyên nhân từng bug.
- **Một commit rất lớn:** có thể chứa format, mã sinh tự động hoặc thay đổi diện rộng; nên tách khỏi các thay đổi nghiệp vụ nhỏ khi phân tích.
- **Lịch sử ngắn:** dự án mới hoặc thiếu commit chi tiết chưa đủ bằng chứng để nói “rất ít thay đổi” hay “thiết kế ổn định”.

Bằng chứng từ lịch sử đáng tin hơn khi có thể nối ba điểm: **một yêu cầu nghiệp vụ → các vị trí thực sự phải chỉnh sửa → rủi ro hoặc công sức quan sát được**.

## 6. Ví dụ xuyên suốt: nghi vấn Duplicate Code và Shotgun Surgery

Giả sử một ứng dụng bán hàng đang có hai nơi tính phí vận chuyển theo cùng quy tắc. Đoạn mã Java dưới đây chỉ dùng để minh họa cách chẩn đoán:

```java
class CheckoutPricing {
    static long shippingFee(long totalVnd) {
        return totalVnd >= 500_000L ? 0L : 30_000L;
    }
}

class InvoicePricing {
    static long shippingFee(long totalVnd) {
        return totalVnd >= 500_000L ? 0L : 30_000L;
    }
}
```

**Quan sát từ mã:** công thức trùng nhau. **Giả thuyết:** hai lớp đang có hai bản triển khai của cùng chính sách; khi thay đổi ngưỡng, việc sửa hai nơi có thể gây sai lệch. **Điều chưa biết:** liệu hóa đơn lưu giá trị đã chốt của đơn hàng hay phải tính lại; hai hàm có cùng đầu vào nghiệp vụ và phạm vi áp dụng không?

### Bước 1 — Đặt câu hỏi để kiểm tra giả thuyết

1. `CheckoutPricing.shippingFee()` và `InvoicePricing.shippingFee()` có luôn nhận **cùng định nghĩa `totalVnd`** không?
2. Hóa đơn cần hiện phí **ở thời điểm đặt hàng** hay phí theo **chính sách hiện tại**?
3. Có nơi thứ ba tính phí (email, export, báo cáo, mobile app) không?
4. Các thay đổi chính sách trong lịch sử có thường đụng cả hai lớp không?

Nếu hóa đơn được phép tính theo chính sách khác hoặc đại diện một thời điểm khác, **không được gộp công thức chỉ vì giống chữ**.

### Bước 2 — Kiểm tra đầu vào biên và tính nhất quán

Một test JUnit 5 nhỏ có thể diễn đạt **cả kỳ vọng theo đặc tả đã xác nhận và tính nhất quán giữa hai nơi**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ShippingFeeConsistencyTest {
    @Test
    void matchesPolicyAtBoundary() {
        assertEquals(30_000L, CheckoutPricing.shippingFee(499_999L));
        assertEquals(0L, CheckoutPricing.shippingFee(500_000L));
        assertEquals(0L, CheckoutPricing.shippingFee(500_001L));
    }

    @Test
    void invoiceAndCheckoutAgreeForSameInput() {
        long totalVnd = 500_000L;
        assertEquals(
            CheckoutPricing.shippingFee(totalVnd),
            InvoicePricing.shippingFee(totalVnd)
        );
    }
}
```

Nếu một người sửa `CheckoutPricing` từ `500_000L` lên `700_000L` mà quên `InvoicePricing`, bài test nhất quán có thể phát hiện sai lệch đối với dữ liệu được chọn phù hợp, chẳng hạn `600_000L`. Nhưng với đầu vào `500_000L`, **cả hai phiên bản cũng có thể cho kết quả khác nhau** sau thay đổi này. Để kiểm tra chính xác chính sách mới, phải **cập nhật expected value theo yêu cầu mới**; không lấy việc hai hàm đồng ý nhau làm chứng cứ chúng cùng đúng.

Khi các nguồn dùng giá trị chốt của đơn hàng, test tích hợp nên xác nhận hóa đơn và email hiển thị **cùng khoản phí đã lưu**, thay vì tính lại sau một lần đổi cấu hình.

### Bước 3 — Xem diff và lịch sử thay đổi

Tìm những lần có thay đổi ngưỡng hoặc điều kiện vận chuyển. Với mỗi commit liên quan, ghi:

- Chính sách nào đã đổi; có yêu cầu nghiệp vụ hoặc issue giải thích không?
- Bao nhiêu nơi **sửa lại cùng một phép tính**? Có phải chỉ là update hiển thị/test?
- Có bug hoặc PR kế tiếp sửa phần bị bỏ sót không?
- Một nguyên nhân thay đổi có đang lan qua các trách nhiệm không liên quan không?

Nếu nhiều lần cùng phải sửa công thức ở checkout và hóa đơn, nghi vấn **Duplicate Code** có bằng chứng mạnh hơn; nếu nhóm thường phải tìm và cập nhật hàng loạt nơi cho cùng yêu cầu, **Shotgun Surgery** cũng được củng cố.

### Bước 4 — Ra quyết định theo mức độ tin cậy

| Phát hiện sau kiểm chứng | Kết luận hợp lý | Hành động cân nhắc |
| --- | --- | --- |
| Hai công thức là cùng một chính sách; commit và test cho thấy nguy cơ lệch | Smell có cơ sở | Tập trung chính sách tại một điểm sở hữu; bảo vệ test |
| Hai công thức thuộc hai chính sách độc lập | Giống cú pháp nhưng chưa chắc có smell | Giữ tách biệt và ghi rõ lý do nghiệp vụ |
| Hai nơi đã cho kết quả khác đặc tả | Có **bug** đã được kiểm chứng; có thể kèm smell | Sửa hành vi theo đặc tả, xác minh test; xem xét refactor riêng |
| Chưa rõ hóa đơn dùng phí chốt hay phí tính lại | Bằng chứng chưa đủ | Xác nhận nghiệp vụ, đọc caller và dữ liệu lưu trước khi thay cấu trúc |

**Refactoring** là thay đổi cấu trúc nội bộ trong khi giữ hành vi bên ngoài theo đặc tả. **Đổi mức miễn phí từ 500.000đ thành 700.000đ** là thay đổi yêu cầu; **gom logic tính phí vào `ShippingFeePolicy`** là refactoring. Nên có cách kiểm chứng riêng cho hai thay đổi để tránh lẫn lỗi nghiệp vụ và lỗi tái cấu trúc.

## 7. Kết hợp ba nguồn bằng chứng cho năm smell thường gặp

| Giả thuyết | Từ mã | Từ test | Từ lịch sử | Phản ví dụ phải xem |
| --- | --- | --- | --- | --- |
| **Long Method** | Một phương thức xử lý nhiều bước khác trách nhiệm | Muốn test một quy tắc phải dựng nhiều phụ thuộc ngoài phạm vi | Các thay đổi nhỏ liên tiếp đụng những phần khác nhau trong cùng hàm | Thuật toán dài nhưng nhất quán, dễ theo dõi |
| **Large Class** | Những cụm phương thức/dữ liệu ít liên quan | Test của một tính năng luôn phải khởi tạo tài nguyên tính năng khác | Lớp thay đổi vì nhiều loại yêu cầu độc lập | Facade/adapter có vai trò điều phối rõ ràng |
| **Duplicate Code** | Nhiều bản cài đặt của một quy tắc | Kiểm tra cùng trường hợp biên, có nguy cơ cho kết quả khác nhau | Các bản sao nhiều lần cùng đổi hoặc lệch phiên bản | Hai quy tắc có vòng đời độc lập |
| **Feature Envy** | Phương thức lấy hàng loạt dữ liệu của đối tượng khác để tính quy tắc | Test cần biết nhiều chi tiết nội bộ của đối tượng bị truy cập | Thay đổi cấu trúc đối tượng kéo theo sửa logic ở nơi khác | Logic nằm ngoài có chủ đích do giới hạn tầng kiến trúc |
| **Shotgun Surgery** | Một quyết định được phân tán ở nhiều điểm | Tích hợp lỗi khi sót một nhánh cập nhật | Nhiều PR nhỏ phải sửa lại cùng nhóm file vì một quy tắc | Thay đổi đa tầng hợp lệ (API, schema, UI, test) |

Bảng là **gợi ý điều tra**, không yêu cầu mọi smell phải đồng thời có đủ ba nguồn bằng chứng. Một lỗi thiết kế có thể rất rõ dù lịch sử ngắn; ngược lại, một khu vực thay đổi thường xuyên chưa chắc có smell.

## 8. Ghi hồ sơ bằng chứng để người khác có thể kiểm tra lại

Một hồ sơ ngắn, gắn với file và phiên bản cụ thể, giúp cả nhóm bàn về **sự kiện đã thấy** thay vì cảm giác.

```text
Tên nghi vấn:
  Duplicate Code trong tính phí vận chuyển

Phạm vi:
  CheckoutPricing.shippingFee, InvoicePricing.shippingFee
  Phiên bản/commit khảo sát: <revision>

Giả thuyết:
  Hai nơi biểu diễn cùng một chính sách nên dễ lệch khi thay đổi.

Bằng chứng từ mã:
  Hai phương thức dùng cùng ngưỡng và công thức.
  Cần xác nhận totalVnd cùng ý nghĩa nghiệp vụ.

Bằng chứng từ test:
  Có test dưới/đúng/trên ngưỡng cho checkout.
  Chưa thấy test tích hợp đối chiếu giá trị trên hóa đơn.

Bằng chứng từ lịch sử:
  Liệt kê các commit liên quan, các diff và lần bỏ sót nếu có.
  Chưa kiểm tra => ghi "chưa kiểm tra", không ghi là "không có".

Bằng chứng phản bác/giới hạn:
  Hóa đơn có thể phải dùng số tiền đã chốt tại thời điểm mua.

Tác động:
  Có nguy cơ kết quả hiển thị không nhất quán khi đổi chính sách.

Độ tin cậy:
  Trung bình (cấu trúc rõ, nhưng còn thiếu xác nhận nghiệp vụ).

Bước tiếp theo:
  Xác nhận yêu cầu thời điểm chốt phí và bổ sung test tích hợp.
  Nếu cùng một chính sách, chọn nơi sở hữu rồi mới refactor.
```

Một hồ sơ tốt chứa cả **bằng chứng phản bác**. Nếu điều tra cho thấy nghi vấn ban đầu sai, hãy cập nhật kết luận. Không cần cố bảo vệ nhãn “smell” ban đầu.

### Gợi ý xếp ưu tiên

Với mỗi vấn đề, cân nhắc đồng thời:

- **Mức tác động:** lỗi ở đây có ảnh hưởng đến tiền, dữ liệu, an toàn hay nhiều luồng người dùng không?
- **Khả năng tái diễn:** khu vực có thường phải sửa do thay đổi yêu cầu hoặc bug không?
- **Mức tự tin:** đã có đặc tả rõ, test đáng tin và bằng chứng từ mã/lịch sử chưa?
- **Chi phí can thiệp:** thay đổi phạm vi nào, cần migration/kiểm thử tích hợp ra sao, có nguy cơ tạo phụ thuộc mới không?

Ví dụ, một quy tắc tính tiền bị lặp và vừa gây chênh lệch hóa đơn thường cần ưu tiên cao hơn một phương thức dài trong tiện ích hiếm dùng nhưng dễ hiểu và test tốt. **Ưu tiên dựa trên ảnh hưởng thực tế**, không dựa vào số lượng cảnh báo.

## 9. Những bẫy thường gặp khi chẩn đoán

1. **Kết luận từ một ảnh chụp mã:** LOC cao, một khối trùng hoặc tên lớp lớn chỉ là lý do để đọc tiếp.
2. **Đếm file trong commit rồi gọi Shotgun Surgery:** sửa API, schema, UI và test có thể là thay đổi nhiều tầng hoàn toàn hợp lệ; phải xem *lý do* mỗi file đổi.
3. **Tin rằng test xanh nghĩa là không có rủi ro:** test có thể không bao phủ nhánh quan trọng, thiếu assertion hoặc chỉ phản ánh hành vi cũ.
4. **Tin rằng coverage cao nghĩa là thiết kế tốt:** coverage đo mức thực thi, không đo sự rõ ràng của trách nhiệm và chi phí thay đổi.
5. **Dùng Git blame để quy trách nhiệm cho cá nhân:** dòng cuối cùng được sửa không nhất thiết chứa nguồn gốc vấn đề; lịch sử còn bị ảnh hưởng bởi reformat, merge và squash.
6. **Gộp mọi đoạn mã giống nhau:** phải kiểm tra ý nghĩa nghiệp vụ và lý do thay đổi trước khi tạo hàm/chính sách dùng chung.
7. **Refactor trước khi hiểu dữ liệu:** đặc biệt nguy hiểm với tiền, giao dịch và bản ghi lịch sử; dữ liệu đã chốt có thể không được tính lại theo chính sách hiện tại.
8. **Phân tích quá lâu mà không ra quyết định:** khi bằng chứng đã đủ cho một thay đổi nhỏ, có test bảo vệ và rủi ro chấp nhận được, hãy hành động rồi đánh giá kết quả.

## 10. Bài tập vận dụng

Giả sử lớp `OrderManager` có 900 dòng, 35 phương thức; trong ba lần cập nhật khuyến mãi gần nhất, mỗi lần sửa 4–6 file. Coverage tổng của module là 85%.

**Hãy tự điều tra thay vì kết luận ngay:**

1. Với `OrderManager`, nhóm phương thức nào dùng chung dữ liệu? Nhóm nào thay đổi vì các yêu cầu độc lập? Có vai trò điều phối hợp lệ nào không?
2. Với ba lần cập nhật khuyến mãi, file nào sửa **cùng một quy tắc** và file nào chỉ cập nhật test, API hoặc giao diện?
3. Coverage 85% bao gồm những nhánh và assertion nào? Có test cho ngưỡng bằng đúng giá trị quy định, nhiều mã giảm giá, hoàn đơn không?
4. Bằng chứng nào có thể **bác bỏ** nghi vấn Large Class, Duplicate Code hoặc Shotgun Surgery?
5. Bạn sẽ ghi **mức tự tin**, **tác động** và **bước tiếp theo nhỏ nhất** như thế nào?

Gợi ý: con số 900 dòng, 35 phương thức, 4–6 file và 85% coverage **chưa đủ** để quyết định refactor. Chúng giúp xác định thứ tự khảo sát. Hãy đọc trách nhiệm, diff thực tế và test có ý nghĩa trước khi lựa chọn kỹ thuật.

## Ghi nhớ

Khi nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy** hay **Shotgun Surgery**, hãy đi từ **giả thuyết → mã nguồn → test → lịch sử thay đổi → bối cảnh nghiệp vụ → quyết định**. Mã chỉ ra cấu trúc, test xác định những hành vi được bảo vệ, lịch sử cho thấy chi phí thay đổi từng xuất hiện. Cả ba nguồn cần được diễn giải cùng nhau để chọn refactoring phù hợp và tránh sửa máy móc.
