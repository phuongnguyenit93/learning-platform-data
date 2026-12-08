# Dấu hiệu mã có vấn đề (Code Smell) là gì và vì sao cần nhận diện?

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **code smell** là gì, phân biệt nó với bug, lỗi bảo mật và một quyết định thiết kế có chủ đích.
- Nhận diện những biểu hiện ban đầu của **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**.
- Giải thích vì sao các dấu hiệu ấy làm tăng chi phí thay đổi và rủi ro bảo trì, đồng thời biết khi nào chúng có thể là cảnh báo giả.
- Đề xuất cách **kiểm chứng bằng ngữ cảnh, test, lịch sử thay đổi và chỉ số** trước khi chọn hướng refactoring.

## 1. Code smell là gì?

**Code smell** (thường dịch là *mùi mã* hoặc *dấu hiệu mã có vấn đề*) là một đặc điểm quan sát được trong mã nguồn khiến ta **nghi ngờ** rằng thiết kế hoặc cách phân chia trách nhiệm đang gây khó khăn cho việc hiểu, sửa, kiểm thử hay mở rộng hệ thống.

Ví dụ: một hàm xử lý đơn hàng vừa kiểm tra dữ liệu, tính giảm giá, gọi cổng thanh toán, ghi cơ sở dữ liệu và gửi email. Hàm đó có thể vẫn trả kết quả đúng với tất cả test hiện tại. Tuy nhiên, mỗi yêu cầu nhỏ về giảm giá có nguy cơ chạm vào luồng thanh toán hoặc gửi email. Cách tổ chức mã ấy đáng được xem xét.

Điểm cốt lõi là: **smell là tín hiệu để điều tra, không phải kết luận rằng mã đã sai**. Ta phải hỏi: *Ai chịu trách nhiệm cho quy tắc này? Khi quy tắc thay đổi, cần sửa ở đâu? Có test nào bảo vệ hành vi hiện tại?*

### Smell khác những vấn đề thường bị nhầm lẫn ra sao?

| Khái niệm | Bản chất | Ví dụ |
| --- | --- | --- |
| **Bug** | Hệ thống cho ra hành vi sai so với yêu cầu. | Đơn hàng 600.000đ vẫn bị tính phí vận chuyển dù quy tắc quy định miễn phí từ 500.000đ. |
| **Code smell** | Cấu trúc mã gợi ý rủi ro về thiết kế hoặc khả năng bảo trì; hành vi có thể vẫn đúng. | Công thức phí vận chuyển nằm ở ba nơi và cả ba đang cho kết quả như nhau. |
| **Lỗ hổng bảo mật** | Hệ thống có điểm yếu có thể bị khai thác. | Đầu vào từ người dùng được nối trực tiếp vào câu truy vấn SQL. |
| **Technical debt** (nợ kỹ thuật) | Chi phí tương lai do một quyết định kỹ thuật hoặc thiết kế chưa phù hợp; có thể được chấp nhận có chủ đích. | Đội ngũ tạm để logic tính phí trong controller nhằm đáp ứng thời hạn, biết rằng việc mở rộng sẽ tốn công. |
| **Vấn đề phong cách** | Mã không thống nhất với quy ước đọc/định dạng, chưa chắc phản ánh lỗi thiết kế. | Một file dùng cách đặt tên khác quy ước dự án. |

Một smell có thể là *biểu hiện* của nợ kỹ thuật, nhưng hai khái niệm không đồng nhất. Và dù không phải bug, smell vẫn có thể tạo điều kiện cho bug xuất hiện khi hệ thống thay đổi.

## 2. Vì sao cần nhận diện code smell?

Phần lớn phần mềm sống lâu hơn lần triển khai đầu tiên. Yêu cầu kinh doanh thay đổi, lỗi cần được sửa và thành viên mới phải hiểu mã. Một thiết kế khó thay đổi sẽ tạo chi phí lặp lại ở mỗi lần phát triển.

### 2.1. Giảm chi phí hiểu và sửa mã

Nếu một quy tắc chỉ nằm trong một thành phần có trách nhiệm rõ ràng, người phát triển dễ xác định nơi cần sửa. Ngược lại, khi phải lần theo nhiều nhánh điều kiện và nhiều lớp không liên quan, thời gian đọc hiểu thường tăng lên.

### 2.2. Hạn chế lỗi phát sinh khi thay đổi

Giả sử chính sách miễn phí vận chuyển đổi từ **500.000đ** lên **700.000đ**. Nếu checkout, hóa đơn và email xác nhận mỗi nơi tự tính phí, người sửa dễ bỏ sót một nơi. Kết quả là hệ thống hiển thị các số tiền không nhất quán. **Duplicate Code** và **Shotgun Surgery** là hai tín hiệu có thể xuất hiện trong tình huống này.

### 2.3. Làm rõ trách nhiệm và ranh giới thay đổi

Một lớp xử lý đồng thời giảm giá, thanh toán, lưu dữ liệu và gửi thông báo có nhiều lý do khác nhau để phải thay đổi. Khi các trách nhiệm đan xen, việc chỉnh sửa một tính năng có thể ảnh hưởng các tính năng khác. Nhận diện smell giúp ta đặt lại câu hỏi: *Trách nhiệm nào thực sự thuộc về thành phần này?*

### 2.4. Giúp kiểm thử, đánh giá tác động và bàn giao dễ hơn

Đơn vị mã có trách nhiệm hẹp thường dễ tạo dữ liệu test, mô phỏng phụ thuộc và quan sát kết quả hơn. Thành viên mới cũng dễ lần theo một luồng nghiệp vụ khi tên hàm, ranh giới lớp và nguồn của quy tắc nhất quán.

Các lợi ích trên là **mục tiêu để đánh giá**, không phải kết quả tự động của việc chia nhỏ hàm hoặc tăng số lượng lớp. Refactoring thiếu chủ đích đôi khi còn làm mã khó theo dõi hơn.

## 3. Năm code smell thường gặp

Các smell dưới đây đều nói về **rủi ro thiết kế** nhưng xuất hiện ở những cấp độ khác nhau: phương thức, lớp, đoạn logic, quan hệ giữa đối tượng và phạm vi thay đổi của một yêu cầu.

### 3.1. Long Method — phương thức quá dài hoặc quá nhiều việc

**Dấu hiệu:** một phương thức chứa nhiều bước nghiệp vụ, nhiều nhánh `if/else`, vòng lặp lồng nhau, biến tạm phải nhớ xuyên suốt, hoặc trộn lẫn tính toán với truy cập dữ liệu và tác dụng phụ.

Ví dụ một phương thức `checkout()` tự thực hiện hết các công việc sau:

```text
checkout(order)
 ├─ Kiểm tra thông tin người nhận
 ├─ Kiểm tra tồn kho
 ├─ Tính từng khoản giảm giá
 ├─ Tính phí vận chuyển
 ├─ Gọi cổng thanh toán
 ├─ Ghi đơn hàng
 └─ Gửi email xác nhận
```

**Vì sao đáng lo:** người đọc phải giữ nhiều ngữ cảnh trong đầu; việc sửa một nhánh dễ ảnh hưởng nhánh khác; test cho một quy tắc nhỏ có thể phải dựng cả cơ sở dữ liệu, cổng thanh toán và dịch vụ email.

**Cần kiểm chứng:** độ dài thực sự có đi kèm nhiều trách nhiệm không? Một hàm dài mô tả tuần tự một thuật toán nhất quán có thể dễ hiểu hơn nhiều hàm nhỏ đặt tên mơ hồ.

**Hướng xử lý có thể phù hợp:** `Extract Method` để tách các bước có ý nghĩa, `Replace Temp with Query` khi thích hợp, hoặc chuyển logic nghiệp vụ sang thành phần có trách nhiệm rõ ràng. Hàm điều phối vẫn có thể giữ vai trò gọi các bước theo thứ tự.

### 3.2. Large Class — lớp gánh quá nhiều trách nhiệm

**Dấu hiệu:** lớp có nhiều nhóm phương thức và dữ liệu ít liên quan, phụ thuộc vào nhiều hệ thống, hoặc nhiều nhóm trong dự án phải liên tục sửa cùng một lớp vì những lý do khác nhau.

Ví dụ `OrderService` vừa định giá sản phẩm, kiểm tra tồn kho, hoàn tiền, kết xuất PDF, gửi email và tính doanh thu. Đó có thể là một lớp “tập trung mọi thứ” thay vì một thành phần có trách nhiệm nhất quán.

**Vì sao đáng lo:** nhiều thay đổi không liên quan cùng đổ về một file, tạo xung đột khi làm việc nhóm và tăng phạm vi kiểm thử hồi quy.

**Cần kiểm chứng:** các phương thức có dùng chung một nhóm dữ liệu và cùng phục vụ một trách nhiệm không? Một lớp nhiều dòng được sinh tự động hoặc một lớp ánh xạ dữ liệu chưa chắc là Large Class có hại.

**Hướng xử lý có thể phù hợp:** `Extract Class` theo nhóm trách nhiệm, tách chính sách tính giá khỏi xử lý thanh toán, dùng đối tượng phụ trách cụ thể thay vì chia lớp chỉ để đạt một giới hạn số dòng.

### 3.3. Duplicate Code — logic lặp ở nhiều nơi

**Dấu hiệu:** hai hoặc nhiều đoạn mã mô tả **cùng một quy tắc** nhưng được cài đặt độc lập, có thể khác tên biến hoặc cách viết.

Ví dụ rút gọn bằng Java:

```java
BigDecimal checkoutShippingFee(Order order) {
    if (order.total().compareTo(new BigDecimal("500000")) >= 0) {
        return BigDecimal.ZERO;
    }
    return new BigDecimal("30000");
}

BigDecimal receiptShippingFee(Order order) {
    if (order.total().compareTo(new BigDecimal("500000")) >= 0) {
        return BigDecimal.ZERO;
    }
    return new BigDecimal("30000");
}
```

Hai phương thức đang đồng ý với nhau. Vấn đề xuất hiện khi chính sách đổi mà chỉ một nơi được cập nhật.

**Vì sao đáng lo:** một yêu cầu nghiệp vụ cần sửa nhiều bản sao; chúng dễ lệch nhau theo thời gian và gây hành vi không nhất quán.

**Cần kiểm chứng:** hai đoạn có *thật sự cùng ý nghĩa nghiệp vụ* và cùng lý do thay đổi không? Hai công thức trùng cú pháp hôm nay nhưng thuộc hai chính sách độc lập có thể không nên bị ép dùng chung.

**Hướng xử lý có thể phù hợp:** `Extract Method` hoặc đưa quy tắc vào một đối tượng chính sách/chức năng dùng chung, kèm test thể hiện các trường hợp biên. Tránh tạo tầng trừu tượng phức tạp chỉ vì vài dòng giống nhau.

### 3.4. Feature Envy — phương thức “quan tâm” dữ liệu lớp khác hơn lớp của mình

**Dấu hiệu:** phương thức liên tục gọi getter của một đối tượng khác để tính một quy tắc gắn chặt với chính đối tượng ấy, trong khi lớp hiện tại chỉ nên sử dụng kết quả.

Ví dụ `InvoiceReport` tự tính số tiền còn phải thu bằng cách truy cập nhiều trường của `Invoice`:

```java
class InvoiceReport {
    BigDecimal remainingAmount(Invoice invoice) {
        return invoice.getSubtotal()
            .add(invoice.getTax())
            .subtract(invoice.getPaidAmount());
    }
}
```

Nếu đây là quy tắc của hóa đơn, một cách tổ chức có thể rõ trách nhiệm hơn là:

```java
class Invoice {
    // Các trường subtotal, tax, paidAmount và constructor được lược bỏ.
    BigDecimal remainingAmount() {
        return subtotal.add(tax).subtract(paidAmount);
    }
}

class InvoiceReport {
    String render(Invoice invoice) {
        return "Còn phải thu: " + invoice.remainingAmount();
    }
}
```

**Vì sao đáng lo:** quy tắc của hóa đơn bị đặt ngoài nơi sở hữu dữ liệu; thay đổi cấu trúc `Invoice` có thể làm hỏng nhiều lớp truy cập trực tiếp.

**Cần kiểm chứng:** phương thức đang thực thi hành vi thuộc về đối tượng nào? Nếu `Invoice` chỉ là DTO có chủ đích hoặc việc di chuyển tạo phụ thuộc sai tầng kiến trúc, không nên máy móc chuyển phương thức.

**Hướng xử lý có thể phù hợp:** `Move Method` hoặc giới thiệu phương thức nghiệp vụ trong thành phần sở hữu quy tắc; duy trì đúng ranh giới domain, persistence và presentation.

### 3.5. Shotgun Surgery — một thay đổi nhỏ phải “bắn” vào nhiều nơi

**Dấu hiệu:** để thực hiện một thay đổi nghiệp vụ tương đối nhỏ, lập trình viên phải sửa nhiều lớp hoặc file rải rác, thường nằm ngoài phạm vi trách nhiệm mà ta dự kiến.

Ví dụ đổi ngưỡng miễn phí vận chuyển buộc phải sửa:

```text
CheckoutService       -> tính tiền khi đặt hàng
InvoiceGenerator      -> tổng tiền trên hóa đơn
ConfirmationEmail     -> số tiền trong email
OrderReport           -> số tiền trong báo cáo
```

Nếu cả bốn nơi tự cài đặt chính sách, đây là tín hiệu mạnh rằng quy tắc đang bị phân tán.

**Vì sao đáng lo:** dễ bỏ sót file, khó rà soát hết tác động và tăng nguy cơ một luồng vẫn dùng quy tắc cũ.

**Cần kiểm chứng:** số lượng file đổi có phải do **một quy tắc bị rải rác**, hay do một thay đổi hợp lệ cần cập nhật giao diện, API, dữ liệu và test ở các tầng khác nhau? Không phải mọi thay đổi chạm nhiều file đều là smell.

**Hướng xử lý có thể phù hợp:** gom chính sách vào điểm sở hữu rõ ràng, để các nơi khác gọi chung; `Move Method`, `Extract Class` hoặc tập trung cấu hình có thể là lựa chọn, tùy nguyên nhân.

> **Phân biệt nhanh:** `Duplicate Code` mô tả *logic giống nhau tồn tại ở nhiều chỗ*; `Shotgun Surgery` mô tả *hệ quả khi một yêu cầu phải sửa nhiều chỗ*. Chúng thường đi cùng nhau nhưng không đồng nghĩa.

### Bảng đối chiếu nhanh

| Smell | Câu hỏi phát hiện | Rủi ro chính | Hướng refactoring thường cân nhắc |
| --- | --- | --- | --- |
| **Long Method** | Một phương thức có nhiều bước và nhiều lý do thay đổi không? | Khó hiểu, khó test từng quy tắc | Extract Method; tách logic nghiệp vụ |
| **Large Class** | Một lớp đang sở hữu bao nhiêu trách nhiệm độc lập? | Liên kết cao, xung đột sửa đổi | Extract Class; tách trách nhiệm |
| **Duplicate Code** | Có cùng một quy tắc được cài đặt nhiều lần không? | Các bản sao dần lệch nhau | Extract Method; dùng chung chính sách |
| **Feature Envy** | Logic của đối tượng A có đang nằm ở B không? | Đóng gói yếu, phụ thuộc dữ liệu bên ngoài | Move Method; đưa hành vi về nơi phù hợp |
| **Shotgun Surgery** | Một thay đổi nhỏ thường bắt buộc sửa những file nào? | Dễ bỏ sót khi sửa, hồi quy cao | Tập trung trách nhiệm và điểm thay đổi |

## 4. Một tình huống thực tế: đổi chính sách phí vận chuyển

Một nền tảng bán hàng quy định đơn hàng từ 500.000đ được miễn phí vận chuyển. Khi ra mắt, hệ thống hoạt động đúng. Sau đó, bộ phận kinh doanh muốn đổi ngưỡng thành 700.000đ.

Người phát triển tìm được quy tắc trong luồng checkout, sửa ngưỡng và thấy test checkout chạy xanh. Tuy nhiên hóa đơn vẫn dùng 500.000đ; email xác nhận hiển thị số tiền khác checkout.

Ta có thể phân tích theo trình tự:

1. **Quan sát:** một quy tắc có nhiều bản triển khai (nghi vấn `Duplicate Code`); cùng một yêu cầu phải sửa ở nhiều nơi (nghi vấn `Shotgun Surgery`).
2. **Xác định trách nhiệm:** phí vận chuyển thuộc về chính sách định giá/vận chuyển; hóa đơn và email nên nhận kết quả đã tính thay vì tự quyết định ngưỡng.
3. **Bảo vệ hành vi:** thêm hoặc kiểm tra test cho đơn dưới ngưỡng, đúng ngưỡng, trên ngưỡng và kết quả hiển thị giữa các kênh. Xác nhận rõ yêu cầu ngưỡng cũ và mới; đừng tự suy diễn trường hợp biên.
4. **Cải thiện cấu trúc:** nếu các nơi dùng cùng một chính sách, tạo `ShippingPolicy` hoặc `ShippingFeeCalculator` làm điểm tính chung. Các thành phần checkout, hóa đơn và email dùng một kết quả nhất quán.
5. **Kiểm tra lại:** chạy test liên quan và so sánh hành vi mong đợi. Sau thay đổi, đánh giá xem lần điều chỉnh tiếp theo có còn đòi hỏi sửa công thức ở nhiều nơi hay không.

Một mô hình trách nhiệm đơn giản:

```mermaid
flowchart TD
    A["Yêu cầu đặt hàng"] --> B["Checkout"]
    B --> C["ShippingFeeCalculator"]
    C --> D["Kết quả phí vận chuyển"]
    D --> E["Tổng tiền đơn hàng"]
    E --> F["Hóa đơn"]
    E --> G["Email xác nhận"]
```

Sơ đồ trên minh họa **một nguồn chịu trách nhiệm tính chính sách**. Trong hệ thống thật, hóa đơn có thể lưu số tiền đã chốt tại thời điểm đặt hàng thay vì tính lại theo chính sách mới; đó là một ràng buộc nghiệp vụ cần được giữ nguyên khi refactor. Điểm quan trọng là các kênh không tự suy diễn hoặc tái triển khai cùng một quy tắc.

## 5. Kiểm chứng một smell trước khi kết luận

Các chỉ số và công cụ phân tích tĩnh giúp **định vị nơi đáng xem**, nhưng không thể tự quyết định mã có cần refactoring hay không.

### 5.1. Đọc ngữ cảnh và lịch sử thay đổi

Hãy xác định trách nhiệm của thành phần, luồng nghiệp vụ sử dụng nó và ranh giới kiến trúc hiện tại. Với Shotgun Surgery, xem lịch sử commit hoặc pull request: liệu các thay đổi tương tự nhiều lần đi qua cùng một nhóm file? Với Duplicate Code, xác minh các bản sao có cùng nguyên tắc nghiệp vụ, phiên bản chính sách và vòng đời hay không.

### 5.2. Đọc test hiện có và kiểm tra trường hợp biên

Test trả lời hai câu hỏi riêng:

- **Hành vi cần bảo toàn là gì?** Ví dụ tổng tiền, làm tròn tiền, đơn hàng ở đúng ngưỡng, hủy đơn, hoàn tiền.
- **Có đủ mức tự tin để thay đổi cấu trúc không?** Test unit bảo vệ quy tắc; test tích hợp giúp bắt lỗi tại ranh giới cơ sở dữ liệu, thanh toán, API hoặc hiển thị.

Nếu test còn thiếu, có thể bổ sung **characterization test** (*test ghi nhận hành vi hiện có*) trước khi sửa cấu trúc. Lưu ý: test ghi nhận hiện trạng không chứng minh hiện trạng đúng với yêu cầu; cần đối chiếu nghiệp vụ để tránh “đóng băng” một bug.

### 5.3. Dùng chỉ số như gợi ý, không phải phán quyết

| Chỉ số hoặc bằng chứng | Giúp gợi ý điều gì? | Vì sao chưa đủ để kết luận? |
| --- | --- | --- |
| Độ dài phương thức/lớp (LOC) | Vị trí có thể khó đọc hoặc đang ôm nhiều việc | Thuật toán nhất quán hoặc mã sinh tự động cũng có thể dài |
| Cyclomatic complexity / mức lồng nhánh | Số đường thực thi và độ khó kiểm tra có thể tăng | Một thuật toán phức tạp hợp lệ có thể cần nhiều nhánh |
| Số phụ thuộc, mức liên kết (coupling) | Thành phần có thể tác động nhiều nơi khác | Một lớp điều phối ở tầng ứng dụng có thể cần kết nối nhiều dịch vụ |
| Mức lặp và vị trí các đoạn tương tự | Nơi có thể có chung một quy tắc | Giống cú pháp không đồng nghĩa giống trách nhiệm |
| Tần suất sửa file và các file thường cùng đổi | Vị trí dễ phát sinh xung đột hoặc Shotgun Surgery | Thay đổi qua nhiều tầng hệ thống đôi khi là yêu cầu bình thường |
| Độ bao phủ test và lỗi hồi quy | Mức bảo vệ hành vi và nơi từng gặp rủi ro | Coverage cao không đảm bảo assertion tốt hay nghiệp vụ đúng |

**Không có ngưỡng phổ quát** như “quá 30 dòng chắc chắn là Long Method” hay “hơn 10 phương thức chắc chắn là Large Class”. Chỉ số cần đi cùng mục đích của thành phần, mức độ thay đổi và chi phí thực tế của việc sửa nó.

### 5.4. Cân nhắc mức ưu tiên

Một smell thường đáng ưu tiên khi nó nằm trong luồng nghiệp vụ quan trọng, hay thay đổi, từng gây lỗi hồi quy, hoặc khiến một yêu cầu nhỏ tốn nhiều lần sửa và kiểm tra. Smell ở mã ổn định, ít sử dụng hoặc cần một lần chuyển đổi rất rủi ro có thể được ghi nhận và xử lý sau.

Có thể tự đánh giá theo ba câu hỏi:

1. **Tác động:** nếu sửa sai, bao nhiêu hành vi hoặc người dùng bị ảnh hưởng?
2. **Tần suất:** khu vực này có thường thay đổi theo yêu cầu mới không?
3. **Mức tự tin:** đã hiểu trách nhiệm và có test đủ tốt để refactor an toàn chưa?

Đừng chọn refactoring chỉ vì công cụ đưa ra cảnh báo với điểm số cao.

## 6. Quy trình nhận diện và cải thiện an toàn

Một cách tiếp cận thực tế gồm sáu bước:

1. **Ghi nhận tín hiệu cụ thể.** Thay cho “code xấu”, nêu “quy tắc miễn phí vận chuyển đang tính ở ba lớp” hoặc “mỗi lần sửa giảm giá phải đổi năm file”.
2. **Kiểm chứng nguyên nhân.** Đọc caller, trách nhiệm của lớp, dữ liệu và lịch sử thay đổi. Xem đây là một quy tắc hay nhiều quy tắc chỉ đang giống nhau.
3. **Xác lập hành vi mong đợi.** Đối chiếu yêu cầu; chạy test sẵn có, bổ sung test cho nhánh quan trọng và trường hợp biên nếu cần.
4. **Chọn một thay đổi cấu trúc có mục tiêu.** Chẳng hạn `Extract Method` cho một bước phức tạp, `Extract Class` cho trách nhiệm độc lập, hoặc `Move Method` khi hành vi nằm sai nơi sở hữu.
5. **Refactor thành từng bước nhỏ.** Giữ hành vi quan sát được nhất quán theo yêu cầu; chạy test sau mỗi bước quan trọng. Tránh đồng thời sửa quy tắc nghiệp vụ và tái cấu trúc lớn, vì khi test hỏng sẽ khó tìm nguyên nhân.
6. **Đánh giá hiệu quả.** Kiểm tra người đọc có dễ tìm quy tắc hơn không, số nơi cần đổi cho cùng một yêu cầu có giảm không, test có dễ viết hơn không, phụ thuộc mới có phù hợp ranh giới kiến trúc không.

**Refactoring** là thay đổi cấu trúc bên trong nhằm cải thiện thiết kế **mà vẫn giữ nguyên hành vi bên ngoài**. Nếu yêu cầu chuyển ngưỡng phí từ 500.000đ sang 700.000đ, đó là **thay đổi hành vi nghiệp vụ**; việc gom logic vào một chính sách dùng chung là **refactoring**. Trên thực tế hai công việc có thể nằm trong cùng kế hoạch nhưng nên được xác minh riêng.

## 7. Những kết luận vội cần tránh

- **“Mã dài là mã tệ.”** Độ dài là một dấu hiệu để đọc kỹ hơn. Chất lượng còn phụ thuộc độ rõ của thuật toán và tính nhất quán của trách nhiệm.
- **“Thấy hai đoạn giống nhau thì phải gộp.”** Nếu chúng biểu diễn hai quy tắc độc lập, dùng chung có thể khiến lần thay đổi sau tạo phụ thuộc giả.
- **“Một thay đổi qua nhiều file chắc chắn là Shotgun Surgery.”** Thêm một thuộc tính có thể hợp lý khi phải cập nhật schema, API, giao diện và test. Vấn đề là một *quy tắc* bị phân tán thiếu trách nhiệm rõ ràng.
- **“Chỉ cần tool báo smell là đủ.”** Công cụ không biết đầy đủ lịch sử thiết kế, ngữ cảnh nghiệp vụ và yêu cầu vận hành.
- **“Refactor càng nhiều càng tốt.”** Mỗi trừu tượng mới có chi phí học và bảo trì. Cải thiện chỉ có ý nghĩa khi giúp mã dễ hiểu, dễ thay đổi hoặc ít rủi ro hơn trong bối cảnh thực tế.

## 8. Tự kiểm tra sau bài học

Hãy xem một dự án bạn đang làm hoặc một đoạn mã quen thuộc, rồi thử trả lời:

1. Khi chính sách nghiệp vụ đổi, bạn tìm **nguồn sự thật duy nhất** của quy tắc ở đâu? Có các bản sao khác không?
2. Có phương thức hay lớp nào khiến bạn phải hiểu nhiều trách nhiệm cùng lúc? Đó là rủi ro có thật hay chỉ là mã dài về hình thức?
3. Một thay đổi nhỏ gần đây cần chỉnh bao nhiêu nơi? Vì sao các nơi đó phải cùng thay đổi?
4. Nếu refactor hôm nay, test nào sẽ chứng minh các hành vi quan trọng vẫn được giữ? Trường hợp biên nào dễ bị bỏ quên?
5. Sau refactoring, dấu hiệu nào chứng minh tình hình tốt hơn: ít nơi phải sửa hơn, trách nhiệm rõ hơn, test đơn giản hơn hay giảm lỗi hồi quy?

**Ghi nhớ:** Code smell là điểm khởi đầu của một câu hỏi về thiết kế. Hãy quan sát dấu hiệu, hiểu ngữ cảnh, kiểm chứng rủi ro rồi mới quyết định có cần refactoring và nên dùng kỹ thuật nào.
