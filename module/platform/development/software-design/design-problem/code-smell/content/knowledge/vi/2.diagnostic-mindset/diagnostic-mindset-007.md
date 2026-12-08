# Phân biệt sửa triệu chứng cục bộ với điều chỉnh ranh giới trách nhiệm

Trong bảo trì phần mềm, ta thường nhìn thấy **triệu chứng** trước khi hiểu **nguyên nhân thiết kế**: một phương thức quá dài, hai nơi kiểm tra cùng một điều kiện, lớp phải sửa liên tục hoặc một yêu cầu nhỏ lại làm thay đổi nhiều file. Sửa vài dòng có thể giúp công việc trước mắt chạy đúng. Nhưng nếu quy tắc vẫn nằm sai nơi chịu trách nhiệm, những vấn đề tương tự sẽ xuất hiện ở lần thay đổi tiếp theo.

Ngược lại, không phải cứ thấy code smell là cần chia lớp, chuyển phương thức hay tạo dịch vụ mới. Có những lỗi thực sự chỉ thuộc một trường hợp cục bộ; thay đổi ranh giới khi đó làm hệ thống phức tạp thêm mà không giải quyết thêm vấn đề.

Bài học thuộc chương **Tư duy chẩn đoán** này hướng dẫn cách phân biệt hai loại can thiệp: **sửa triệu chứng cục bộ** và **điều chỉnh ranh giới trách nhiệm**. Ta sẽ dùng các dấu hiệu Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để đặt giả thuyết, kiểm tra bằng ngữ cảnh, lịch sử thay đổi, kiểm thử và chỉ số; từ đó chọn refactoring phù hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả chính xác điều đã quan sát, nguyên nhân giả định và vấn đề cần giải quyết.
2. Nhận ra trường hợp sửa tại chỗ là đủ và trường hợp quy tắc đang nằm sai ranh giới.
3. Truy dấu **quyền sở hữu quy tắc**, **lý do thay đổi** và **hướng phụ thuộc** trước khi quyết định chuyển mã.
4. Chọn bước refactoring nhỏ, có kiểm thử bảo vệ, và đánh giá hiệu quả sau thay đổi.

## 1. Hai mức can thiệp có mục đích khác nhau

**Sửa triệu chứng cục bộ** là xử lý vấn đề ở một vị trí giới hạn: sửa điều kiện sai, loại bỏ một nhánh thừa, đổi tên gây hiểu nhầm, trích xuất một phép tính để dễ đọc hoặc bổ sung kiểm thử cho trường hợp biên. Can thiệp này hợp lý nếu **nguồn gốc vấn đề thật sự ở vị trí ấy** và các thành phần khác không phải cùng duy trì một quy tắc.

**Điều chỉnh ranh giới trách nhiệm** là thay đổi thành phần nào *sở hữu* dữ liệu, bất biến, chính sách hoặc hành vi và thành phần nào *chỉ sử dụng* chúng. Việc này có thể dùng Extract Class, Move Method, tách chính sách nghiệp vụ, đóng gói giao diện hoặc đổi hướng phụ thuộc. Mục tiêu là giảm việc phải biết và sửa một quy tắc ở nhiều nơi không thuộc quyền sở hữu quy tắc đó.

| Góc nhìn | Sửa triệu chứng cục bộ | Điều chỉnh ranh giới trách nhiệm |
| --- | --- | --- |
| Câu hỏi chính | “Sai hoặc khó hiểu ở dòng/nhánh nào?” | “Ai phải sở hữu quyết định này, và ai chỉ nên dùng kết quả?” |
| Phạm vi | Một hàm, một nhánh, một biểu thức hoặc một điểm tích hợp. | Quan hệ giữa hàm, lớp, module, tầng hoặc dịch vụ. |
| Tác động mong muốn | Sửa lỗi cụ thể, giảm độ rối tại chỗ, làm một bước dễ đọc/kiểm thử hơn. | Gom lý do thay đổi, giữ bất biến ở đúng nơi, giảm phụ thuộc và sửa lặp lại. |
| Dấu hiệu thành công | Lỗi được sửa, trường hợp biên có test, đoạn mã dễ hiểu hơn. | Lần đổi quy tắc sau cần ít điểm sửa hơn, đúng một nơi chịu trách nhiệm quyết định. |
| Rủi ro thường gặp | Che triệu chứng nhưng giữ nguyên quy tắc phân tán. | Trừu tượng hóa quá sớm, tạo lớp trung gian và phụ thuộc mới. |

Hai mức này **không loại trừ nhau**. Một lỗi đang ảnh hưởng người dùng có thể cần bản sửa nhỏ ngay; sau khi bảo vệ hành vi bằng test, nhóm mới chuyển quy tắc về đúng ranh giới. Cũng có khi một lần Extract Function đơn giản là bước đầu tiên của quá trình phân tách trách nhiệm, chứ chưa phải lời giải cuối cùng.

### 1.1. “Ranh giới trách nhiệm” là gì?

Ranh giới trách nhiệm xác định **ai có quyền quyết định** một quy tắc và **ai phụ thuộc** vào quyết định ấy. Nó không nhất thiết trùng với một file hoặc một lớp. Đôi khi ranh giới là một hàm thuần, một đối tượng chính sách, một module nghiệp vụ hoặc một dịch vụ độc lập.

Để nhìn ra ranh giới, hãy trả lời bốn câu:

- **Quy tắc:** Thành phần nào biết điều kiện đúng/sai của một quyết định nghiệp vụ?
- **Dữ liệu và bất biến:** Thành phần nào có đủ thông tin để duy trì quy tắc ấy nhất quán?
- **Lý do thay đổi:** Ai chịu trách nhiệm khi yêu cầu thay đổi, và những thành phần nào phải thay đổi theo?
- **Phụ thuộc:** Thành phần tiêu thụ cần biết cách tính hay chỉ cần nhận kết quả?

Ví dụ, màn hình quản trị có trách nhiệm hiển thị trạng thái “Được hoàn tiền”. Nhưng việc **một khoản thanh toán có đủ điều kiện hoàn tiền hay không** là quyết định nghiệp vụ. Màn hình có thể hiển thị kết quả mà không nên trở thành nơi duy nhất định nghĩa điều kiện đó.

## 2. Đừng nhầm nơi lỗi xuất hiện với nơi lỗi bắt nguồn

Một lỗi hiển thị trên giao diện chưa chắc là lỗi của tầng giao diện. Một phép tính trong API chưa chắc là trách nhiệm của bộ điều khiển API. Nơi ta *phát hiện* vấn đề và nơi ta nên *sửa gốc* có thể khác nhau.

Xét tình huống: khách hàng không được hoàn tiền mặc dù khoản thanh toán còn trong thời hạn cho phép.

| Tầng quan sát | Điều nhìn thấy | Giả thuyết cần kiểm chứng |
| --- | --- | --- |
| Giao diện | Nút “Hoàn tiền” bị vô hiệu hóa. | UI đang tính điều kiện sai, hoặc nhận dữ liệu chính sách sai từ API. |
| API | API từ chối yêu cầu hoàn tiền. | Logic kiểm tra điều kiện có thể không thống nhất với màn hình. |
| Tác vụ tự động | Job xử lý hoàn tiền theo một ngưỡng khác. | Cùng quy tắc nghiệp vụ có thể bị sao chép ở nhiều luồng. |
| Tầng nghiệp vụ | Không có thành phần nào sở hữu chính sách hoàn tiền. | Nguyên nhân có thể là ranh giới trách nhiệm bị phân tán. |

Nếu chỉ sửa điều kiện của nút bấm, giao diện trông đúng hơn nhưng API hoặc job vẫn có thể trả quyết định khác. Ngược lại, nếu API đã cung cấp trạng thái đủ điều kiện đúng và UI chỉ ánh xạ sai một trường, sửa UI là đủ. **Chẩn đoán phải đi theo đường đi của quyết định**, thay vì dừng ở nơi có biểu hiện đầu tiên.

### 2.1. Phân biệt ba câu hỏi dễ bị gộp làm một

1. **Hành vi hiện tại sai ở đâu?** Cần tái hiện và xác định sai lệch có thể quan sát.
2. **Vì sao thay đổi hoặc sửa lỗi lại khó?** Cần xem trách nhiệm, sự lặp lại và hướng phụ thuộc.
3. **Can thiệp nào đáng thực hiện lúc này?** Cần cân nhắc mức tác động, kiểm thử, thời gian, phạm vi tương thích và chi phí duy trì.

Một bug nghiêm trọng đòi hỏi khắc phục hành vi; điều đó **không tự động chứng minh** cần thiết kế lại toàn bộ module. Tương tự, code smell có thể tồn tại khi kết quả đang đúng, nhưng khiến mỗi lần bổ sung quy tắc mới dễ phát sinh bug.

## 3. Dùng code smell để điều tra nguyên nhân, không chọn kỹ thuật bằng tên gọi

| Code smell | Sửa triệu chứng thường thấy | Khi nào cần xét lại ranh giới? | Bằng chứng phân biệt |
| --- | --- | --- | --- |
| **Long Method** | Extract Function để rút ngắn một phương thức. | Phương thức vừa điều phối luồng, vừa tự quyết định chính sách giá, quyền truy cập hoặc trạng thái nghiệp vụ. | Các đoạn thay đổi vì lý do độc lập, khó test riêng, bug thường xuyên xuất hiện ở bước không liên quan. |
| **Large Class** | Chia file, nhóm phương thức hoặc tách helper. | Lớp sở hữu nhiều vòng đời/chính sách độc lập, các nhóm phát triển phải sửa đụng nhau. | Nhóm phương thức ít liên hệ nghiệp vụ; lịch sử thay đổi tạo các cụm trách nhiệm khác nhau. |
| **Duplicate Code** | Dùng hàm chung cho các dòng giống nhau. | Một quy tắc duy nhất bị định nghĩa ở nhiều luồng và đã bị cập nhật lệch. | Các bản sao có chung chủ sở hữu, chung đặc tả và phải thay đổi đồng bộ. |
| **Feature Envy** | Chuyển một hàm sang lớp có nhiều dữ liệu được đọc. | Hàm đang thực thi bất biến của đối tượng khác thay vì chỉ định dạng hoặc điều phối dữ liệu. | Quyền quyết định nằm ở đối tượng/chính sách khác; chuyển hành vi giúp giảm phụ thuộc đúng hướng. |
| **Shotgun Surgery** | Tạo script sửa nhiều file hoặc thêm cờ cấu hình ở mỗi nơi. | Một thay đổi của **cùng quy tắc** buộc cập nhật nhiều thành phần không nên biết chi tiết quy tắc. | Nhiều commit cùng sửa một điều kiện; từng có lỗi vì bỏ sót một điểm cập nhật. |

Đặc biệt với **Shotgun Surgery**, “một yêu cầu sửa nhiều file” chưa đủ kết luận. Thêm trường mới từ cơ sở dữ liệu qua API đến giao diện có thể đòi hỏi nhiều file vì mỗi tầng thực hiện hợp đồng riêng. Nhưng nếu tất cả tầng **tự tính cùng một điều kiện hoàn tiền**, trách nhiệm có thể đang bị nhân bản.

Với **Feature Envy**, “truy cập nhiều thuộc tính của đối tượng khác” cũng chỉ là dấu hiệu. Một bộ xuất CSV đọc nhiều trường của đơn hàng là hợp lý khi chỉ chuyển định dạng dữ liệu; chuyển bộ xuất CSV vào mô hình nghiệp vụ có thể làm mô hình phụ thuộc ngược vào tầng trình bày.

## 4. Ca thực hành xuyên suốt: chính sách hoàn tiền bị phân tán

### 4.1. Yêu cầu nghiệp vụ và hiện trạng

Giả sử hệ thống quy định: một khoản thanh toán **PAID** được hoàn trong **30 × 24 giờ** kể từ lúc thanh toán; số tiền yêu cầu phải lớn hơn 0 và không vượt quá số tiền còn có thể hoàn. Ta cố ý chọn mốc “30 × 24 giờ” để ví dụ không nhập nhằng giữa thời lượng và 30 ngày theo lịch.

Thông tin khoản thanh toán:

~~~typescript
type Payment = {
  id: string;
  status: "PAID" | "VOID";
  paidAtMs: number;
  remainingRefundableCents: number;
};

type RefundRequest = {
  paymentId: string;
  requestedCents: number;
};

const REFUND_WINDOW_MS = 30 * 24 * 60 * 60 * 1000;
~~~

Hai luồng độc lập có cùng phép kiểm tra:

~~~typescript
// Ở logic dựng nút hoàn tiền của màn hình quản trị.
function showRefundButton(
  payment: Payment,
  requestedCents: number,
  nowMs: number
): boolean {
  return payment.status === "PAID"
    && nowMs >= payment.paidAtMs
    && nowMs - payment.paidAtMs <= REFUND_WINDOW_MS
    && requestedCents > 0
    && requestedCents <= payment.remainingRefundableCents;
}

// Ở luồng xử lý yêu cầu hoàn tiền phía máy chủ.
function acceptRefundRequest(
  payment: Payment,
  requestedCents: number,
  nowMs: number
): boolean {
  return payment.status === "PAID"
    && nowMs >= payment.paidAtMs
    && nowMs - payment.paidAtMs <= REFUND_WINDOW_MS
    && requestedCents > 0
    && requestedCents <= payment.remainingRefundableCents;
}
~~~

Hai hàm có thể nằm ở những ứng dụng hoặc kho mã khác nhau; đoạn mã đặt cạnh nhau chỉ để thấy quy tắc bị lặp. Khi chính sách đổi từ 30 × 24 giờ thành 14 × 24 giờ, nhóm sửa máy chủ nhưng quên sửa phía hiển thị. Người quản trị thấy nút khả dụng rồi nhận lỗi từ API.

**Triệu chứng:** Nút bấm cho phép một trường hợp mà API từ chối.  
**Nguyên nhân khả dĩ:** UI và server tự quyết định cùng một chính sách.  
**Tác hại đã quan sát:** Hai luồng trả kết quả khác nhau khi chính sách thay đổi.

### 4.2. Sửa nhanh triệu chứng chưa giải quyết được quyền sở hữu

Một bản sửa cấp thời có thể đổi hằng số của UI thành 14 ngày và bổ sung test cho nút bấm. Đây là một sửa lỗi có ích vì khôi phục trải nghiệm hiện tại. Nhưng **lần thay đổi chính sách tiếp theo vẫn đòi cập nhật ít nhất hai nơi**. Nếu nguyên nhân là chính sách bị nhân bản, vấn đề cấu trúc chưa được giải quyết.

Một cách “dọn mã” khác là trích xuất điều kiện thành helper ở UI, rồi để phía server tiếp tục có helper riêng. Dòng code ngắn hơn, nhưng quyền quyết định vẫn phân tán. Kết quả của Extract Function tại một tầng chưa chứng minh đã sửa xong **Duplicate Code** và **Shotgun Surgery** giữa các tầng.

### 4.3. Xác định đúng ranh giới

Hãy phân vai:

- **RefundPolicy** sở hữu quy tắc đủ điều kiện hoàn tiền và lý do từ chối.
- **RefundApplicationService** điều phối việc lấy dữ liệu, đánh giá chính sách, gọi cổng thanh toán, ghi nhận kết quả và phát thông báo.
- **API** chuyển đổi hợp đồng HTTP, xác thực/ủy quyền truy cập và phản hồi quyết định.
- **Giao diện** hiển thị khả năng hoàn tiền do backend trả về, đồng thời xử lý trải nghiệm và trạng thái bất đồng bộ.
- **Kho dữ liệu và cổng thanh toán** thực hiện lưu trữ, tích hợp, bảo đảm tính đúng đắn của thao tác liên quan đến tiền.

~~~mermaid
flowchart TD
    UI["Giao diện quản trị"] --> API["API hoàn tiền"]
    API --> APP["RefundApplicationService"]
    JOB["Tác vụ hoàn tiền"] --> APP
    APP --> POLICY["RefundPolicy: quyết định điều kiện"]
    APP --> STORE["PaymentStore: đọc/ghi dữ liệu"]
    APP --> GATEWAY["PaymentGateway: yêu cầu hoàn tiền"]
    APP --> NOTICE["NotificationPort: gửi thông báo"]
~~~

Sơ đồ nhấn mạnh một điểm: giao diện và job có thể có **cách kích hoạt** khác nhau, nhưng không cần tự giữ một bản sao điều kiện hoàn tiền. Giao diện nên lấy quyết định hiện tại từ API; ở bước thực thi, máy chủ vẫn phải đánh giá lại dựa trên dữ liệu mới nhất.

### 4.4. Tách quy tắc thành phép quyết định thuần

Một chính sách có đầu vào rõ ràng và không tự thực hiện I/O thường dễ kiểm thử hơn:

~~~typescript
type RefundReason =
  | "PAYMENT_NOT_PAID"
  | "OUTSIDE_WINDOW"
  | "INVALID_AMOUNT";

type RefundDecision =
  | { allowed: true }
  | { allowed: false; reason: RefundReason };

function evaluateRefund(
  payment: Payment,
  requestedCents: number,
  nowMs: number
): RefundDecision {
  if (payment.status !== "PAID") {
    return { allowed: false, reason: "PAYMENT_NOT_PAID" };
  }

  const elapsedMs = nowMs - payment.paidAtMs;
  if (elapsedMs < 0 || elapsedMs > REFUND_WINDOW_MS) {
    return { allowed: false, reason: "OUTSIDE_WINDOW" };
  }

  if (
    !Number.isInteger(requestedCents)
    || requestedCents <= 0
    || requestedCents > payment.remainingRefundableCents
  ) {
    return { allowed: false, reason: "INVALID_AMOUNT" };
  }

  return { allowed: true };
}
~~~

Đây là phần **chính sách**, không phải toàn bộ quy trình hoàn tiền. Một application service có thể dùng kết quả để từ chối hoặc tiếp tục thao tác, còn API cung cấp kết quả đánh giá cho UI:

~~~typescript
// Trong API xem trước: trả quyết định cho giao diện hiển thị.
const previewDecision = evaluateRefund(
  currentPayment,
  requestedCents,
  currentTimeMs
);

// Trong xử lý thực thi: lấy dữ liệu mới và đánh giá lại.
const executionDecision = evaluateRefund(
  latestPayment,
  request.requestedCents,
  executionTimeMs
);

if (!executionDecision.allowed) {
  throw new Error(executionDecision.reason);
}

// Tiếp theo: thao tác hoàn tiền và ghi nhận kết quả
// bằng cơ chế giao dịch, idempotency và xử lý lỗi phù hợp.
~~~

Các biến trong ví dụ trên đại diện cho dữ liệu đã được application service lấy từ nguồn đáng tin; đoạn mã minh họa điểm gọi, chưa phải triển khai đầy đủ cho xử lý tiền. Thao tác thực tế cần giải quyết **đồng thời**, **idempotency**, kết quả từ cổng thanh toán và tính nhất quán khi ghi nhận. Việc tách chính sách **không thay thế** các bảo đảm ấy.

**Lợi ích đúng trọng tâm:** lần đổi thời hạn hoàn tiền sau này cập nhật ở nơi sở hữu chính sách, còn API, job và UI tiêu thụ kết quả. Nếu các hệ thống triển khai riêng, cần thiết kế hợp đồng hoặc cách phân phối chính sách/version phù hợp; không mặc định tạo một lời gọi mạng đồng bộ cho mỗi nút bấm.

### 4.5. Xác minh rằng đã sửa nguyên nhân

Kiểm thử chính sách theo các trường hợp cụ thể:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Thanh toán PAID, thời điểm hiện tại bằng thời điểm thanh toán, hoàn số tiền hợp lệ. | Cho phép. |
| Thanh toán PAID đúng tại mốc 30 × 24 giờ, số tiền hợp lệ. | Cho phép, vì ví dụ quy định biên trên bao gồm. |
| Thời điểm hiện tại sau hạn đúng 1 ms. | Từ chối vì quá hạn. |
| Thời điểm hiện tại trước thời điểm thanh toán. | Từ chối vì thời gian không hợp lệ. |
| Thanh toán VOID, số tiền và thời gian hợp lệ. | Từ chối vì trạng thái. |
| Số tiền bằng 0, âm, không nguyên hoặc lớn hơn số còn được hoàn. | Từ chối vì số tiền. |

Ngoài unit test, cần kiểm tra **contract/API test** để UI nhận cùng quyết định và mã lý do; **integration test** cho luồng ghi nhận thanh toán; test cho hai yêu cầu hoàn đồng thời nếu đây là rủi ro thực tế. Một bản refactor chỉ hoàn thành khi hành vi quan sát bên ngoài và các cam kết tích hợp vẫn đúng.

## 5. Phản ví dụ: khi sửa cục bộ là lựa chọn đúng

Giả sử API đã trả đúng số tiền bằng đơn vị nhỏ nhất của tiền tệ, còn trang quản trị hiển thị nhầm 125.000 thành 1.250.000 vì dùng sai định dạng. Không có bằng chứng rằng quy tắc tính tiền nằm sai tầng; dữ liệu backend và các kênh khác đều đúng.

Ở đây, việc sửa bộ định dạng tại tầng giao diện, bổ sung test cho các trường hợp số 0, số lớn và cách hiển thị theo locale là **đủ mục đích**. Chuyển chức năng định dạng giao diện vào đối tượng **Payment** chỉ vì nó dùng thuộc tính **amountCents** sẽ làm mô hình nghiệp vụ lệ thuộc nhu cầu trình bày.

Một ví dụ khác: phương thức dài vì thực hiện tuần tự nhiều bước điều phối, nhưng mỗi bước gọi đến chính sách chuyên trách, thay đổi của một chính sách không buộc sửa phương thức này, và test luồng rõ ràng. Có thể Extract Function để dễ đọc nếu cần; chưa có cơ sở để tách thêm dịch vụ hoặc thay đổi ranh giới nghiệp vụ.

**Tiêu chuẩn thực dụng:** Nếu sau khi sửa lỗi cục bộ, không còn quy tắc trùng lặp, không có lý do thay đổi bị chia sai, cũng không có chi phí bảo trì đáng kể chưa được giải quyết, thì không cần mở rộng thành refactor kiến trúc.

## 6. Bốn phép thử để kiểm tra ranh giới trách nhiệm

### 6.1. Phép thử “một lý do thay đổi”

Chọn một thay đổi nghiệp vụ cụ thể, ví dụ “thời hạn hoàn tiền giảm còn 14 ngày”. Liệt kê nơi **phải thay đổi vì chính sách** và nơi **chỉ cần hiển thị kết quả**. Nếu rất nhiều nơi đều phải sửa cùng biểu thức, có khả năng quy tắc đang bị nhân bản.

Nhưng đừng vội kết luận mọi commit sửa nhiều file đều là Shotgun Surgery: một hợp đồng API mới có thể hợp lý khi sửa DTO, tài liệu và UI. Điều đáng nghi là nhiều nơi phải **cùng quyết định một quy tắc**.

### 6.2. Phép thử “chủ sở hữu bất biến”

Hỏi: “Nếu ai đó vi phạm điều kiện này, đối tượng hoặc thành phần nào phải bảo vệ hệ thống?” Ví dụ, cổng API có thể xác thực request, nhưng bất biến “không hoàn vượt số tiền còn lại” thuộc nghiệp vụ và cơ chế ghi nhận thanh toán. Đặt điều kiện chỉ ở UI là sai vì job hoặc client khác vẫn có thể vượt qua.

Khi một quy tắc liên quan nhiều thực thể, nó có thể thuộc **domain service/policy** thay vì ép vào một thực thể đơn lẻ. Đừng áp dụng Move Method máy móc chỉ để giảm số lượng truy cập thuộc tính của một đối tượng.

### 6.3. Phép thử “hướng phụ thuộc”

Tầng nghiệp vụ có cần biết HTTP status, nút bấm, CSV hoặc cơ chế gửi email để ra quyết định không? Nếu có, cần kiểm tra xem chi tiết hạ tầng/trình bày đã rò vào chính sách hay chưa.

Một hướng thường có lợi là thành phần thực thi I/O phụ thuộc vào chính sách, còn chính sách không biết cách I/O được thực hiện. Tuy nhiên, chính sách vẫn có thể cần dữ liệu đầu vào do tầng ngoài cung cấp. **Tách trách nhiệm không đồng nghĩa phủ nhận nhu cầu dữ liệu**.

### 6.4. Phép thử “cô lập khi kiểm thử”

Có thể kiểm tra quy tắc với dữ liệu đầu vào và đầu ra đơn giản mà không phải mở kết nối cơ sở dữ liệu, gọi HTTP hay giả lập quá nhiều đối tượng không liên quan không? Nếu không, có thể quy tắc đang trộn với điều phối và tích hợp.

Nhưng một phép đo số mock cao **không tự chứng minh thiết kế sai**. Test tích hợp vốn cần nhiều phụ thuộc. Hãy phân biệt test của *quy tắc* và test của *quy trình*.

## 7. Bằng chứng nào đủ mạnh để đề xuất thay đổi ranh giới?

Khi thấy code smell, đừng mở PR refactor chỉ với mô tả “mã này xấu”. Hãy thu thập những dấu vết gắn với chi phí thật:

| Bằng chứng | Cách xác minh | Ý nghĩa và giới hạn |
| --- | --- | --- |
| **Lịch sử thay đổi** | Xem vài commit/PR sửa cùng một chính sách và các file phải cập nhật. | Chứng minh mức lan truyền thay đổi; cần đọc mục đích của từng file để tránh đếm nhầm thay đổi xuyên tầng hợp lệ. |
| **Lỗi lệch quy tắc** | Tái hiện hai kênh cho hai quyết định khác nhau trên cùng dữ liệu nghiệp vụ. | Bằng chứng mạnh cho chính sách không đồng nhất; vẫn cần xác nhận hai kênh phải dùng cùng chính sách. |
| **Sơ đồ phụ thuộc** | Vẽ chiều gọi, vòng phụ thuộc và nơi đặt điều kiện nghiệp vụ. | Giúp thấy ranh giới; sơ đồ không thay thế đặc tả và test. |
| **Khả năng kiểm thử** | Thử viết unit test cho quy tắc mà không khởi tạo tầng I/O. | Phát hiện trách nhiệm bị trộn; phải xét mục đích của từng loại test. |
| **Tần suất và chi phí sửa** | Thống kê số điểm sửa, vòng review, lỗi hồi quy, thời gian thêm biến thể. | Giúp chọn ưu tiên; kết quả chịu ảnh hưởng bởi độ phức tạp của tính năng. |
| **Chỉ số cấu trúc** | Xem độ dài hàm/lớp, độ phức tạp nhánh, mức kết dính và phụ thuộc. | Dùng để khoanh vùng cần đọc, không xem ngưỡng là bằng chứng kết luận. |

Một chỉ số “số file đổi trong mỗi feature” chỉ có ý nghĩa nếu đã tách **file phải đổi do hợp đồng tích hợp** khỏi **file đổi vì đang nhân bản cùng quyết định nghiệp vụ**. Tương tự, một lớp giảm từ 600 xuống 250 dòng không đảm bảo tốt hơn nếu phần còn lại tiếp tục giữ sai trách nhiệm.

## 8. Quy trình chẩn đoán và quyết định theo từng bước

### Bước 1 — Ghi triệu chứng có thể kiểm chứng

Ví dụ: “Sau khi đổi hạn hoàn tiền, nút ở trang quản trị vẫn hiển thị khả dụng trong ngày 20 nhưng API từ chối”. Ghi rõ đầu vào, đầu ra và môi trường tái hiện. Tránh viết “cần Extract Class” ngay từ đầu.

### Bước 2 — Truy vết đường đi của một quyết định

Theo dõi dữ liệu từ nơi nhập tới nơi áp dụng chính sách, lưu trữ và phản hồi. Xác định chính xác **ai đang quyết định**, **ai đang hiển thị** và **ai đang thực thi hậu quả**. Có thể dùng sơ đồ nhỏ hoặc một bảng trách nhiệm, không cần lập tức dựng kiến trúc mới.

### Bước 3 — Nêu các giả thuyết cạnh tranh

- H1: UI chỉ bị lỗi ánh xạ kết quả của API → sửa cục bộ có thể đủ.
- H2: UI và API sao chép một chính sách duy nhất → cần gom quyền quyết định.
- H3: Hai kênh thực sự áp dụng hai hợp đồng hoàn tiền khác nhau → không nên gộp điều kiện một cách mù quáng.

Sau đó tìm bằng chứng có thể **loại trừ** từng giả thuyết: đặc tả nghiệp vụ, kết quả tái hiện, lịch sử commit, test và người chịu trách nhiệm chính sách.

### Bước 4 — Chọn mức can thiệp thấp nhất giải quyết nguyên nhân

Nếu vấn đề là một biểu thức hiển thị sai: sửa biểu thức và test. Nếu một chính sách nằm trong phương thức điều phối: trích xuất quy tắc rồi chuyển về chính sách/domain module phù hợp. Nếu các tầng triển khai rời nhau: thiết kế API trả kết quả quyết định hoặc hợp đồng chia sẻ có version rõ ràng. Không dùng dịch vụ mạng mới chỉ vì hai hàm ngắn giống nhau.

### Bước 5 — Đóng băng các hành vi cần giữ

Viết test cho trường hợp thường, biên, lỗi và hợp đồng công khai. Với mã cũ chưa rõ đặc tả, characterization test giúp ghi nhận hành vi hiện tại, nhưng cần đối chiếu với yêu cầu vì hành vi cũ có thể đang sai. Nếu refactoring tác động giao dịch, sự kiện hoặc side effect, phải kiểm tra cả thứ tự thực thi và khả năng khôi phục lỗi.

### Bước 6 — Thay đổi nhỏ, kiểm tra lại và đo kết quả

Mỗi lần thay đổi nên có câu trả lời rõ: “đã chuyển quyền quyết định gì, từ đâu sang đâu?”, “những nơi tiêu thụ được đơn giản hóa ra sao?”, “điểm nào còn phụ thuộc?”. Đánh giá bằng việc thực hiện một thay đổi nghiệp vụ mẫu trước và sau refactor, không chỉ so sánh số dòng.

~~~mermaid
flowchart TD
    A["Nhận diện triệu chứng"] --> B["Tái hiện và truy vết quyết định"]
    B --> C{"Nhiều nơi có cùng quyền quyết định?"}
    C -->|Không| D["Sửa cục bộ + test liên quan"]
    C -->|Có thể| E["Xác minh chính sách, lý do thay đổi, chủ sở hữu"]
    E --> F{"Cùng một quy tắc thật sự?"}
    F -->|Không| D
    F -->|Có| G["Bảo vệ hành vi, điều chỉnh ranh giới"]
    D --> H["Kiểm tra kết quả và chi phí bảo trì"]
    G --> H
~~~

## 9. Chọn kỹ thuật refactoring theo nguyên nhân đã xác nhận

| Nguyên nhân thực tế | Kỹ thuật có thể phù hợp | Tránh làm gì |
| --- | --- | --- |
| Phương thức dài do nhiều bước của **cùng một luồng**, nhưng khó đọc. | **Extract Function**, đặt tên bước, cải thiện test luồng. | Tạo thêm nhiều service nếu không có trách nhiệm tách biệt. |
| Application service tự thực thi quy tắc nghiệp vụ. | **Extract Function** cho logic thuần, sau đó **Move Method** hoặc **Extract Class** thành policy/domain service. | Chỉ đưa điều kiện sang helper của chính application service rồi tuyên bố hết vấn đề trách nhiệm. |
| Một lớp lớn chứa các nhóm chính sách đổi độc lập. | **Extract Class**, **Move Method**, đóng gói giao diện tiêu thụ. | Chia theo số dòng hoặc nhóm tên hàm mà không xác định lý do thay đổi. |
| Một quy tắc được định nghĩa ở nhiều nơi. | Gom chính sách vào nguồn sở hữu duy nhất, đưa các nơi khác thành consumer. | Gộp những quy tắc chỉ tình cờ giống cú pháp nhưng có vòng đời độc lập. |
| Nhiều thành phần truy cập dữ liệu để tự áp dụng một bất biến. | Đưa hành vi vào domain model hoặc policy phù hợp; công bố thao tác có ý nghĩa nghiệp vụ. | Cho mô hình nghiệp vụ phụ thuộc ngược vào UI, HTTP hoặc persistence cụ thể. |
| Một đổi thay lan qua nhiều tầng do hợp đồng dữ liệu hợp lệ. | Giữ ranh giới, tối ưu cách ánh xạ/kiểm thử hợp đồng nếu cần. | Kết luận Shotgun Surgery chỉ từ số file đã sửa. |

Đừng lấy **DRY (Don't Repeat Yourself)** làm mệnh lệnh gộp mọi đoạn mã giống nhau. Nên tránh **lặp tri thức hoặc chính sách cần đồng bộ**, chứ không nhất thiết tránh mọi cú pháp trùng. Hai cơ chế có thể dùng chung hàm tính toán, nhưng vẫn giữ hai chính sách cấu hình độc lập nếu hai nhóm nghiệp vụ thay đổi độc lập.

## 10. Những thất bại thường gặp khi “sửa thiết kế”

### 10.1. Chuyển mã nhưng không chuyển quyền quyết định

Nhóm thêm **RefundHelper**, nhưng cả UI và API vẫn tự kiểm tra thêm điều kiện riêng. Kết quả là hệ thống có nhiều lớp hơn mà vẫn có nhiều nguồn quy tắc. Muốn đánh giá refactor, hãy kiểm tra **điểm ra quyết định cuối cùng**, không chỉ vị trí các dòng code.

### 10.2. Tạo một lớp “dùng chung” quá rộng

Nhóm dồn mọi chính sách vào **CommonUtils** hoặc **BusinessService**. Mã không còn trùng nhưng mô hình mới có độ kết dính thấp, thay đổi một nghiệp vụ dễ ảnh hưởng nơi khác. Tách theo chủ sở hữu và lý do thay đổi; tên “common” không thay thế việc định nghĩa trách nhiệm.

### 10.3. Tách quá nhiều lớp trung gian

Một quy tắc đơn giản có thể phải đi qua controller → handler → manager → adapter → helper → policy, nhưng các lớp giữa chỉ chuyển tiếp tham số. Độ dài mỗi hàm giảm, song chi phí hiểu hệ thống tăng. Chỉ thêm ranh giới khi nó có trách nhiệm, hợp đồng hoặc lợi ích kiểm thử cụ thể.

### 10.4. Thay đổi hành vi mà tưởng là refactoring

Khi di chuyển logic, nhóm vô tình đổi quy tắc làm tròn, múi giờ, thứ tự ghi dữ liệu hoặc cách xử lý lỗi. Khi đó không còn thuần túy là refactoring giữ nguyên hành vi. Cần xác định rõ phần nào là sửa lỗi nghiệp vụ được chấp nhận và phần nào là thay đổi cấu trúc, với test tương ứng.

### 10.5. Gộp một quyết định nhưng tạo phụ thuộc triển khai không cần thiết

Nếu nhiều dịch vụ độc lập cần kiểm tra cùng chính sách, biến một phép tính thuần thành lời gọi mạng đồng bộ có thể tăng độ trễ và phụ thuộc thời gian chạy. Cần cân nhắc giữa thư viện chính sách có version, API đánh giá chính sách, hoặc dữ liệu quyết định đã được server xác nhận. **Một nguồn chân lý về quy tắc** không nhất thiết tương đương **một điểm gọi mạng duy nhất**.

## 11. Quyết định khi có ràng buộc thời gian

Trong thực tế, có thể phải khôi phục hoạt động trước khi tái cấu trúc. Có thể dùng thứ tự:

1. **Chặn tác hại:** tái hiện bug, sửa điều kiện sai nhỏ nhất và bảo vệ bằng test.
2. **Ghi rõ nguyên nhân chưa xử lý:** nêu các nơi còn nhân bản chính sách hoặc phụ thuộc sai tầng; tạo công việc có phạm vi và tiêu chí hoàn thành.
3. **Đánh giá mức rủi ro:** lỗi có lặp lại, vùng mã có thường thay đổi và có liên quan tiền/dữ liệu/quyền truy cập không?
4. **Refactor có mục đích:** khi đủ bằng chứng và lưới an toàn, chuyển trách nhiệm theo từng bước có thể review.

Nếu bằng chứng yếu và chi phí sửa cấu trúc cao, nhóm có thể chọn giữ nguyên và ghi điều kiện xem xét lại. Đó là quyết định kỹ thuật có trách nhiệm, miễn không nhầm nó với việc đã giải quyết nguyên nhân.

## 12. Bảng ghi quyết định dùng trong code review

Một ghi chú ngắn có thể giúp nhóm thảo luận dựa trên bằng chứng:

| Trường | Ví dụ ghi nhận |
| --- | --- |
| **Triệu chứng** | Nút hoàn tiền hiển thị khả dụng nhưng API trả từ chối ở ngày 20. |
| **Tác hại** | Người quản trị thao tác thất bại; mỗi lần đổi thời hạn phải sửa nhiều luồng. |
| **Giả thuyết** | UI và server đang giữ hai bản sao điều kiện hoàn tiền. |
| **Bằng chứng** | Các hàm kiểm tra giống nhau; PR đổi hạn chỉ cập nhật backend; yêu cầu xác nhận đây là một chính sách chung. |
| **Lựa chọn** | Sửa hiển thị trước; dùng chính sách có một nguồn sở hữu trên máy chủ và trả quyết định qua API. |
| **Kiểm chứng** | Unit test ranh giới thời hạn; contract test API; integration test luồng hoàn tiền và thao tác đồng thời. |
| **Tiêu chí hoàn tất** | UI không tự định nghĩa thời hạn, thay đổi chính sách chỉ sửa ở chủ sở hữu và các test/hợp đồng liên quan đều đạt. |

Mẫu này cũng phù hợp khi **không** refactor: ghi rõ vì sao đây là lỗi cục bộ, có bằng chứng các chính sách không trùng nhau, và điều kiện nào sẽ khiến nhóm đánh giá lại.

## 13. Tự luyện: chọn mức can thiệp

**Tình huống A — Long Method:** Hàm **processImport** dài 180 dòng vì đọc CSV, kiểm tra từng dòng và lập báo cáo lỗi. Việc nhập CSV có một vòng đời độc lập; test bao phủ tốt và các bước chỉ phục vụ quy trình này. Có cần tách thành ba service?

**Hướng phân tích:** Chưa đủ cơ sở. Nếu khó đọc, có thể Extract Function cho các bước thuần để cải thiện hiểu và test; chỉ điều chỉnh ranh giới nếu phát hiện chính sách kiểm tra dữ liệu bị trộn với nhiều nghiệp vụ hoặc phải cập nhật ở nhiều nơi.

**Tình huống B — Shotgun Surgery:** Một quy định giới hạn số lần đăng nhập sai được viết riêng ở API đăng nhập, trang quản trị và tác vụ khóa tài khoản. Hai lần thay quy định đều gây lệch hành vi. Nên chỉ đổi ba hằng số?

**Hướng phân tích:** Đổi hằng số giúp sửa triệu chứng trước mắt, nhưng có bằng chứng quy tắc đang phân tán. Xác minh phạm vi chính sách, chọn thành phần an ninh/định danh có quyền sở hữu quyết định và để các luồng còn lại dùng kết quả; bổ sung test trạng thái khóa và các luồng tích hợp.

**Tình huống C — Feature Envy:** Hàm **renderInvoiceCsvRow** đọc mười thuộc tính hóa đơn chỉ để xuất CSV. Reviewer đề nghị chuyển hàm vào domain entity vì “dùng quá nhiều field”. Có hợp lý không?

**Hướng phân tích:** Không đủ bằng chứng. Đây có thể là trách nhiệm của bộ chuyển đổi định dạng. Chuyển vào domain entity sẽ làm nó biết chi tiết CSV. Nếu bên trong có phép tính thuế nghiệp vụ, hãy xem xét tách **chính phép tính** về chủ sở hữu phù hợp, giữ định dạng CSV ở tầng trình bày/tích hợp.

**Tình huống D — Large Class:** Lớp **AccountService** xử lý đăng ký, xét hạng thành viên, gửi email tiếp thị và xuất báo cáo; lịch sử thay đổi cho thấy ba nhóm yêu cầu khác nhau thường gây xung đột review. Chỉ chia file theo số dòng có đủ không?

**Hướng phân tích:** Không. Cần xác định lý do thay đổi và chủ sở hữu của mỗi chính sách. Có thể giữ application service điều phối, đưa hạng thành viên sang policy phù hợp, đưa email/ báo cáo sang các adapter hoặc thành phần có trách nhiệm riêng, bảo vệ hợp đồng và test của từng luồng.

## Kết luận

Sửa triệu chứng cục bộ là phù hợp khi lỗi thật sự giới hạn trong một vị trí và ranh giới trách nhiệm đang đúng. Điều chỉnh ranh giới là cần thiết khi **quyền quyết định**, **bất biến** hoặc **lý do thay đổi** bị chia sai, khiến nhiều nơi phải cùng hiểu và sửa một chính sách. Muốn phân biệt hai trường hợp, hãy truy vết đường đi của quyết định, đối chiếu nghiệp vụ và lịch sử thay đổi, kiểm tra hướng phụ thuộc, viết test bảo vệ và đo chi phí sửa trước–sau. Các code smell giúp chỉ ra nơi đáng khảo sát; chính bằng chứng về trách nhiệm mới quyết định nên sửa ở mức nào.
