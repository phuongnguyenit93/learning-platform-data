# Xác nhận điểm bàn giao và trách nhiệm giữa các phòng ban

## 1. Vì sao phải kiểm thử điểm bàn giao liên phòng ban?

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (fit–gap) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. ERP kết nối nhiều quy trình: mua hàng tạo nhu cầu cho kho và công nợ; bán hàng tạo yêu cầu giao hàng, hóa đơn và khoản phải thu; sản xuất tiêu thụ nguyên vật liệu và nhập thành phẩm; các nghiệp vụ cuối cùng được phản ánh vào sổ cái và báo cáo.

Một quy trình có thể chạy đúng trong từng phân hệ nhưng vẫn thất bại tại điểm chuyển từ phòng ban này sang phòng ban khác. Đơn mua được tạo nhưng kho không nhận được thông tin; kho đã nhận hàng nhưng mua hàng không nhận được xác nhận; kế toán nhận hóa đơn nhưng thiếu bằng chứng nghiệm thu; bán hàng phát hành đơn nhưng kho không biết ưu tiên giao; bộ phận nghiệp vụ hoàn thành giao dịch nhưng tài chính không nhận được dữ liệu để ghi sổ.

**Điểm bàn giao (handoff point)** là thời điểm một đầu ra, công việc, dữ liệu, chứng từ hoặc quyết định được chuyển từ vai trò/đơn vị chịu trách nhiệm hiện tại sang vai trò/đơn vị tiếp nhận để thực hiện bước tiếp theo. Bàn giao có thể diễn ra giữa hai phòng ban, hai nhóm trong cùng phòng ban, hai hệ thống hoặc giữa doanh nghiệp và đối tác.

**Kiểm thử bàn giao liên phòng ban** xác nhận rằng:

- Bên giao cung cấp đúng đầu vào và hoàn thành các kiểm soát thuộc trách nhiệm của mình.
- Bên nhận nhận được đầu ra đầy đủ, đúng định dạng, đúng thời điểm và có thể tiếp tục xử lý.
- Hai bên hiểu thống nhất trạng thái, điều kiện chấp nhận, thời hạn và cách xử lý ngoại lệ.
- Quyền hạn, trách nhiệm và người chịu trách nhiệm cuối cùng không bị bỏ trống hoặc chồng lấn.
- Việc chuyển giao có dấu vết để truy vết, đối soát và kiểm toán.

**Nguyên tắc:** Một bàn giao chỉ hoàn tất khi bên nhận xác nhận đã tiếp nhận và đầu vào đạt tiêu chí đã thống nhất. Việc gửi email, chuyển trạng thái trên màn hình hoặc đẩy message qua interface tự nó chưa chứng minh bên nhận đã nhận đủ và có thể xử lý.

## 2. Phân biệt bàn giao công việc, bàn giao dữ liệu và bàn giao trách nhiệm

Ba nội dung này thường xảy ra cùng lúc nhưng cần được xác định riêng:

| Loại bàn giao | Nội dung chuyển giao | Câu hỏi kiểm thử |
|---|---|---|
| **Bàn giao công việc** | Một tác vụ hoặc bước xử lý tiếp theo. | Bên nhận biết cần làm gì, khi nào và theo hướng dẫn nào? |
| **Bàn giao dữ liệu/chứng từ** | Dữ liệu, hồ sơ, chứng từ hoặc thông điệp. | Có đủ trường, khóa, file đính kèm, phiên bản và trạng thái không? |
| **Bàn giao quyền xử lý/trách nhiệm** | Quyền tiếp tục xử lý và nghĩa vụ theo dõi kết quả. | Từ thời điểm nào ai chịu trách nhiệm, ai xử lý ngoại lệ và ai đóng quy trình? |

Ví dụ, kho nhận thông báo đơn mua từ hệ thống ERP là bàn giao dữ liệu. Khi kho xác nhận đã nhận đủ thông tin và nhận trách nhiệm chuẩn bị tiếp nhận hàng, đó là bàn giao công việc. Khi kho ghi nhận thực nhận và chuyển xác nhận cho mua hàng/kế toán, trách nhiệm xử lý bước nhận hàng được cập nhật theo quy trình.

Không nên diễn đạt chung chung “đã bàn giao cho kho”. Cần nói rõ kho đã nhận thông tin, đã chấp nhận xử lý, đã thực hiện nhận hàng hay đã hoàn tất kiểm tra chất lượng. Mỗi trạng thái biểu thị một sự kiện khác nhau.

### 2.1. Handoff không xóa trách nhiệm về đầu ra của bên giao

Bên giao chịu trách nhiệm về tính chính xác, đầy đủ và thẩm quyền của thông tin do mình tạo ra. Bên nhận chịu trách nhiệm kiểm tra đầu vào theo tiêu chí đã thống nhất và thực hiện công việc sau khi chấp nhận. Chủ quy trình đầu-cuối chịu trách nhiệm về kết quả tổng thể và việc các điểm bàn giao hoạt động.

Ví dụ:

- Mua hàng chịu trách nhiệm PO được phê duyệt, đúng nhà cung cấp, vật tư, số lượng và điều khoản.
- Kho chịu trách nhiệm kiểm tra thông tin nhận hàng, ghi nhận số lượng thực nhận và vị trí tồn theo quy trình.
- Kế toán phải trả chịu trách nhiệm kiểm tra hóa đơn, PO, receipt và điều kiện ghi nhận công nợ.
- Chủ quy trình Procure-to-Pay chịu trách nhiệm bảo đảm toàn chuỗi mua–nhận–hóa đơn–thanh toán vận hành đúng.

Bên nhận không được mặc nhiên chịu trách nhiệm cho dữ liệu sai từ nguồn chỉ vì đã bấm nút Accept. Ngược lại, bên giao không thể kết thúc trách nhiệm theo dõi chỉ vì đã gửi dữ liệu.

## 3. Mô hình mô tả một điểm bàn giao

Mỗi điểm bàn giao nên được mô tả như một hợp đồng nghiệp vụ có thể kiểm thử. Các trường tối thiểu:

| Thành phần | Nội dung cần xác định |
|---|---|
| Handoff ID | Mã duy nhất của điểm bàn giao. |
| Quy trình | Quy trình đầu-cuối và bước trước/sau. |
| Trigger | Sự kiện hoặc điều kiện làm phát sinh bàn giao. |
| Sender | Vai trò/phòng ban/hệ thống chịu trách nhiệm giao. |
| Receiver | Vai trò/phòng ban/hệ thống tiếp nhận. |
| Process owner | Người chịu trách nhiệm cuối cùng về kết quả đầu-cuối. |
| Input package | Dữ liệu, chứng từ, file, phê duyệt và tham chiếu bắt buộc. |
| Preconditions | Điều kiện phải đạt trước khi gửi. |
| Validation | Kiểm tra bên giao và bên nhận phải thực hiện. |
| Acceptance criteria | Tiêu chí đo được để chấp nhận hoặc từ chối. |
| Acknowledgement | Cách và thời hạn xác nhận đã nhận/đã chấp nhận. |
| Ownership boundary | Thời điểm và phạm vi trách nhiệm chuyển giao. |
| SLA/working calendar | Thời gian xử lý, lịch làm việc và quy tắc quá hạn. |
| Exception path | Cách từ chối, trả lại, bổ sung, escalation hoặc xử lý khẩn cấp. |
| Evidence | Log, trạng thái, chứng từ, timestamp và người xác nhận. |
| Security/SoD | Quyền giao, quyền nhận, quyền duyệt và kiểm soát xung đột. |
| Closure | Điều kiện đóng bàn giao và cập nhật quy trình. |

Một điểm bàn giao có thể được thể hiện trong BPMN, swimlane, RACI, workflow hoặc bảng handoff register. Dù dùng hình thức nào, thông tin trên phải đủ để người kiểm thử xác định đầu vào, hành động, đầu ra và kết quả mong đợi.

### 3.1. Trigger và preconditions

Trigger phải là một sự kiện xác định, ví dụ:

- PO chuyển sang trạng thái Released sau khi đủ phê duyệt.
- Hàng được ghi nhận Goods Receipt sau kiểm tra số lượng.
- Sales Order chuyển sang trạng thái Ready for Fulfillment.
- Kết quả kiểm tra chất lượng chuyển thành Accepted.
- Hóa đơn đã qua kiểm tra ba bên và đủ điều kiện ghi nhận.
- Kỳ kế toán đạt điều kiện đóng theo checklist.

Preconditions là các điều kiện phải đạt trước khi bàn giao. Ví dụ, kho chỉ nhận yêu cầu chuẩn bị nhận hàng khi PO đã phát hành, plant/storage location hợp lệ và thông tin vật tư/UOM đầy đủ. Nếu trigger xảy ra trước preconditions, hệ thống phải chặn, giữ pending hoặc đưa vào exception theo quy tắc.

### 3.2. Input package và tính đầy đủ

Input package cần nêu cụ thể:

- Mã đối tượng và khóa tham chiếu nguồn/đích.
- Phiên bản dữ liệu hoặc chứng từ.
- Pháp nhân, đơn vị, plant, kho hoặc cost center liên quan.
- Số lượng, đơn vị tính, tiền tệ và ngày hiệu lực.
- Trạng thái phê duyệt và các bước đã hoàn thành.
- File đính kèm hoặc chứng từ bắt buộc.
- Người lập, người duyệt và dấu thời gian.

Không chỉ kiểm tra số trường được truyền. Cần xác nhận ý nghĩa của trường, khóa có thể truy vết và dữ liệu thuộc đúng ngữ cảnh tổ chức.

### 3.3. Acceptance criteria

Tiêu chí chấp nhận nên đo được, ví dụ:

- 100% dòng PO có mã vật tư, UOM, số lượng và plant hợp lệ.
- Tổng số lượng trong gói bàn giao khớp với chứng từ đã duyệt.
- Mỗi hóa đơn được liên kết với đúng nhà cung cấp và PO/receipt.
- Bên nhận xác nhận trong SLA đã thống nhất.
- Không có giao dịch trùng theo business key/idempotency key.
- Mọi dòng bị từ chối có reason code và owner xử lý.

Không dùng tiêu chí “dữ liệu đúng” hoặc “bên nhận đã nhận” mà không nêu cách đo và bằng chứng.

## 4. Phân định vai trò bằng RACI và quyền quyết định

### 4.1. RACI cơ bản

- **R – Responsible:** người trực tiếp thực hiện công việc.
- **A – Accountable:** người chịu trách nhiệm cuối cùng và có quyền quyết định kết quả.
- **C – Consulted:** người cần được tham vấn trước quyết định.
- **I – Informed:** người cần được thông báo.

Mỗi hoạt động nên có một A rõ ràng. Có thể có nhiều R hoặc C, nhưng không để mọi người cùng “chịu trách nhiệm” mà không ai có quyền quyết định. RACI là công cụ làm rõ trách nhiệm; nó không thay thế workflow phê duyệt, phân quyền hệ thống hoặc kiểm soát SoD.

### 4.2. RACI cho một số điểm bàn giao ERP

| Hoạt động | Bên giao | Bên nhận | Process owner/A | Vai trò hỗ trợ |
|---|---|---|---|---|
| PO đã duyệt sang kho | Mua hàng | Kho | Chủ quy trình Procure-to-Pay | Finance, Master Data |
| Receipt sang AP | Kho | Kế toán phải trả | Finance/AP owner | Mua hàng, Quality |
| Sales Order sang kho giao hàng | Bán hàng | Kho/Logistics | Order-to-Cash owner | Credit Control, Customer Service |
| Xác nhận giao hàng sang lập hóa đơn | Logistics | Billing/AR | Order-to-Cash owner | Sales, Tax |
| Lệnh sản xuất sang kho cấp phát | Kế hoạch/sản xuất | Kho nguyên liệu | Plan-to-Produce owner | Mua hàng, Quality |
| Thành phẩm sang kho thành phẩm | Sản xuất | Kho thành phẩm | Production/Inventory owner | Quality, Cost Accounting |
| Dữ liệu phân hệ sang GL | Các subledger | Kế toán tổng hợp | Record-to-Report owner | IT/Integration, Finance Control |
| Master data mới sang hệ thống sử dụng | Data steward | Các process owner/consumer | Data owner | IAM, Integration |

Bảng là ví dụ tham chiếu. Doanh nghiệp phải xác định vai trò cụ thể, tên chức danh, thẩm quyền và người thay thế trong tổ chức thực tế.

### 4.3. Quy tắc khi trách nhiệm giao thoa

Nếu bên giao vừa tạo vừa tự duyệt đầu vào, kiểm soát maker-checker có thể bị phá vỡ. Nếu bên nhận có quyền sửa dữ liệu nguồn mà không lưu lịch sử, nguyên nhân lỗi khó truy vết. Nếu process owner không có quyền giải quyết tranh chấp, ngoại lệ sẽ bị chuyển qua lại.

Vì vậy cần xác định:

- Ai được tạo và sửa dữ liệu?
- Ai kiểm tra tính đầy đủ?
- Ai có quyền chấp nhận/từ chối?
- Ai được phê duyệt ngoại lệ?
- Ai chịu trách nhiệm sửa nguồn?
- Ai xác nhận kết quả cuối và đóng quy trình?

## 5. Vòng đời của một lần bàn giao

### 5.1. Các bước chuẩn

1. **Prepare:** bên giao chuẩn bị dữ liệu/chứng từ, hoàn tất kiểm soát trước gửi.
2. **Submit:** bên giao phát hành hoặc chuyển gói bàn giao, có mã tham chiếu.
3. **Receive:** hệ thống/bên nhận xác nhận đã nhận được gói.
4. **Validate:** bên nhận kiểm tra cấu trúc, nội dung, thẩm quyền và điều kiện nghiệp vụ.
5. **Accept hoặc Reject:** bên nhận chấp nhận xử lý hoặc từ chối có lý do.
6. **Process:** bên nhận thực hiện công việc và cập nhật trạng thái.
7. **Return/Confirm:** kết quả hoặc bằng chứng được chuyển về bên liên quan.
8. **Reconcile:** hai bên đối chiếu số lượng, giá trị, trạng thái và khóa.
9. **Close:** process owner xác nhận điểm bàn giao hoàn tất.

~~~~mermaid
flowchart LR
    A[Sender chuẩn bị gói] --> B[Submit và tạo reference]
    B --> C[Receiver xác nhận Received]
    C --> D[Validate dữ liệu và quyền]
    D --> E{Đạt tiêu chí?}
    E -- Không --> F[Reject với reason code và owner]
    F --> G[Sender sửa hoặc bổ sung]
    G --> B
    E -- Có --> H[Accept và chuyển ownership xử lý]
    H --> I[Receiver thực hiện công việc]
    I --> J[Trả kết quả và bằng chứng]
    J --> K[Reconcile]
    K --> L[Process owner xác nhận Close]
~~~~

### 5.2. Phân biệt Received, Accepted và Completed

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| Submitted | Bên giao đã phát hành gói. | PO được gửi cho kho. |
| Received | Bên nhận/kênh nhận đã tiếp nhận thông điệp hoặc hồ sơ. | WMS trả ACK kỹ thuật. |
| Validated | Đầu vào đã qua các kiểm tra đã định nghĩa. | Mã vật tư, plant và UOM hợp lệ. |
| Accepted | Bên nhận nhận trách nhiệm xử lý gói. | Kho chấp nhận yêu cầu chuẩn bị nhận hàng. |
| Processing | Công việc đang được thực hiện. | Kho đang chuẩn bị vị trí nhận. |
| Completed | Bước nghiệp vụ đã hoàn tất và có đầu ra. | Kho ghi nhận receipt theo thực tế. |
| Rejected/Returned | Gói không đạt tiêu chí hoặc cần bổ sung. | Thiếu thông tin lô hoặc chứng từ. |
| Reconciled | Hai bên đã đối chiếu kết quả. | PO/receipt/AP khớp theo phạm vi. |

ACK kỹ thuật chỉ xác nhận Received nếu contract không quy định khác. Không map Received thành Accepted hoặc Completed chỉ để đơn giản hóa dashboard.

### 5.3. Điểm chuyển trách nhiệm

Quy trình phải xác định thời điểm ownership boundary:

- Trước khi bên nhận Accept: bên giao tiếp tục theo dõi và chịu trách nhiệm bổ sung gói.
- Sau khi bên nhận Accept: bên nhận chịu trách nhiệm xử lý bước tiếp theo trong SLA; bên giao vẫn chịu trách nhiệm giải trình dữ liệu nguồn do mình cung cấp.
- Khi Reject: trách nhiệm xử lý nguyên nhân được trả về owner tương ứng; gói không được coi là hoàn tất.
- Khi quá SLA: process owner/escalation owner phải điều phối; không để công việc tự biến mất khỏi hàng đợi.

Chuyển quyền xử lý không có nghĩa chuyển toàn bộ trách nhiệm về chất lượng dữ liệu hoặc nghĩa vụ kiểm soát.

## 6. Điểm bàn giao trong quy trình Procure-to-Pay

### 6.1. Từ yêu cầu mua sang mua hàng

| Nội dung | Quy định cần kiểm thử |
|---|---|
| Bên giao | Bộ phận yêu cầu/đơn vị sử dụng. |
| Bên nhận | Mua hàng. |
| Trigger | Purchase Requisition đã được duyệt. |
| Đầu vào | Mã hàng/dịch vụ, số lượng, UOM, ngày cần, plant/cost center, ngân sách và lý do mua. |
| Bên giao kiểm tra | Nhu cầu hợp lệ, ngân sách/ủy quyền và thông số kỹ thuật. |
| Bên nhận kiểm tra | Thông tin đủ để tìm nguồn, nhóm mua hàng và điều kiện cung ứng. |
| Chấp nhận | PR hợp lệ, không trùng và có owner xử lý. |
| Ngoại lệ | Thiếu thông số, ngân sách, UOM hoặc phê duyệt. |

Kiểm thử cần xác nhận PR bị chặn nếu thiếu phê duyệt hoặc sai cost center; mua hàng nhận được đúng phiên bản yêu cầu; việc trả lại có lý do và thông báo đến đúng người yêu cầu.

### 6.2. Từ mua hàng sang kho

| Nội dung | Quy định cần kiểm thử |
|---|---|
| Bên giao | Mua hàng. |
| Bên nhận | Kho/Receiving. |
| Trigger | PO được phát hành và thuộc phạm vi kho tiếp nhận. |
| Đầu vào | PO/header, dòng hàng, supplier, vật tư, số lượng, UOM, plant, storage location, lịch giao và điều kiện nhận. |
| Bên giao kiểm tra | PO đúng phê duyệt, giá/điều khoản và địa điểm nhận. |
| Bên nhận kiểm tra | Kho/plant hợp lệ, vật tư có thể nhận, thông tin lô và lịch giao đủ. |
| Chấp nhận | WMS/Receiving tạo tham chiếu đến đúng PO/dòng PO và trả trạng thái Accepted. |
| Ngoại lệ | PO bị hủy, thay đổi phiên bản, thiếu master data hoặc mã kho sai. |

Không coi PO đã gửi là hàng đã nhận. Kho phải ghi nhận số lượng thực nhận, UOM, batch/serial và stock status theo thực tế; sau đó mới chuyển kết quả về ERP và các bên liên quan.

### 6.3. Từ kho sang kế toán phải trả

| Nội dung | Quy định cần kiểm thử |
|---|---|
| Bên giao | Kho/Quality/Receiving tùy loại hàng. |
| Bên nhận | AP/Finance. |
| Trigger | Receipt đã ghi nhận và trạng thái chất lượng đáp ứng điều kiện. |
| Đầu vào | Material document, PO/line, số lượng thực nhận, UOM, batch, ngày nhận, chứng từ chất lượng nếu cần. |
| Bên giao kiểm tra | Số lượng thực tế, vị trí, trạng thái tồn và bằng chứng nhận. |
| Bên nhận kiểm tra | Receipt liên kết PO đúng, không trùng, trạng thái được phép đối chiếu hóa đơn. |
| Chấp nhận | Receipt có tham chiếu và dữ liệu đủ cho kiểm tra hóa đơn. |
| Ngoại lệ | Chênh lệch số lượng, hàng bị giữ chất lượng, receipt đảo hoặc thiếu chứng từ. |

AP không nên ghi nhận hóa đơn như đã đủ điều kiện chỉ vì có thông báo nhận hàng. Cần đối chiếu PO–receipt–invoice theo chính sách, xử lý chênh lệch và lưu lý do chấp nhận ngoại lệ.

### 6.4. Từ AP sang Treasury/Ngân hàng

| Nội dung | Quy định cần kiểm thử |
|---|---|
| Bên giao | AP/Finance. |
| Bên nhận | Treasury/Payment Operations và kênh ngân hàng. |
| Trigger | Khoản phải trả đủ điều kiện và lô thanh toán được phê duyệt. |
| Đầu vào | Vendor, invoice, số tiền, currency, due date, beneficiary, bank details, payment method và approval. |
| Bên giao kiểm tra | Công nợ còn mở, không trùng thanh toán, đúng thụ hưởng và phê duyệt. |
| Bên nhận kiểm tra | File/API hợp lệ, quyền gửi, hạn mức và trạng thái từng dòng. |
| Chấp nhận | Mỗi dòng có instruction reference và trạng thái tiếp nhận rõ. |
| Ngoại lệ | Sai beneficiary, tài khoản không hợp lệ, timeout hoặc bị ngân hàng trả. |

ACK cấp lô không chứng minh từng dòng đã được thanh toán. Treasury phải đối chiếu kết quả từng instruction và sao kê; AP chỉ clearing công nợ khi có bằng chứng thực hiện theo chính sách.

## 7. Điểm bàn giao trong quy trình Order-to-Cash

### 7.1. Từ bán hàng sang kiểm soát tín dụng và kho

Bán hàng bàn giao Sales Order đã được xác nhận. Credit Control kiểm tra hạn mức/điều kiện tín dụng; kho/Logistics nhận yêu cầu chuẩn bị giao hàng khi order đủ điều kiện.

Đầu vào cần có customer, ship-to, sales organization, plant, material, quantity, UOM, delivery date, payment terms và trạng thái credit. Kiểm thử phải xác nhận đơn bị giữ nếu vượt hạn mức hoặc thiếu phê duyệt; kho không được nhận yêu cầu giao từ order chưa release.

### 7.2. Từ kho sang logistics và khách hàng

Kho bàn giao hàng đã pick/pack và thông tin lô/serial cho Logistics. Logistics xác nhận carrier, shipment, thời điểm giao và proof of delivery (POD) theo quy trình.

Phân biệt các trạng thái:

- Picked: hàng đã lấy khỏi vị trí.
- Packed: hàng đã đóng gói.
- Goods Issued: đã ghi nhận xuất kho.
- Handed to Carrier: đã bàn giao cho đơn vị vận chuyển.
- Delivered: đã giao đến điểm nhận theo bằng chứng.

Không map tất cả thành một trạng thái “Shipped”. Bên nhận ở bước tiếp theo cần biết sự kiện nào đã xảy ra và bằng chứng nào hỗ trợ việc lập hóa đơn hoặc ghi nhận doanh thu.

### 7.3. Từ Logistics sang Billing/AR

Logistics bàn giao delivery, goods issue và POD theo điều kiện hợp đồng cho Billing. Billing kiểm tra số lượng giao, giá, thuế, điều khoản và thời điểm ghi nhận trước khi phát hành hóa đơn.

Nếu thiếu POD hoặc giao hàng chưa hoàn tất theo điều kiện hợp đồng, hệ thống phải giữ pending hoặc chuyển exception; không tự phát hành hóa đơn chỉ vì có trạng thái pick/pack.

### 7.4. Từ AR sang Cash Application

AR bàn giao danh sách hóa đơn mở và tham chiếu thanh toán cho nhóm Cash Application/Treasury. Nhóm này ghép sao kê/tiền thu với khách hàng, hóa đơn và khoản phải thu.

Kiểm thử cần bao gồm thanh toán một hóa đơn, một khoản thu cho nhiều hóa đơn, thu một phần, chênh lệch phí, không xác định được khách hàng và thông báo ngân hàng bị gửi lặp. Chỉ clearing đúng khoản được ghép và có bằng chứng.

## 8. Điểm bàn giao trong sản xuất và quản lý kho

### 8.1. Kế hoạch sang sản xuất

Planning bàn giao production order hoặc kế hoạch đã phát hành cho Production. Đầu vào gồm vật tư, BOM/routing version, số lượng, ngày bắt đầu/kết thúc, work center, plant và trạng thái phê duyệt.

Production kiểm tra năng lực, phiên bản BOM/routing và khả năng thực hiện. Nếu thiếu nguyên liệu hoặc master data, phải trả trạng thái rõ cho Planning/MRP; không âm thầm nhận kế hoạch rồi để lệnh treo.

### 8.2. Kho nguyên liệu sang sản xuất

Kho bàn giao nguyên liệu đã cấp phát cho lệnh sản xuất. Bằng chứng gồm material, batch/serial, quantity, UOM, storage location, production order và thời điểm issue.

Production xác nhận nhận vật tư; chênh lệch giữa lượng cấp và lượng thực dùng phải được ghi nhận theo quy trình. Kiểm thử phải phát hiện cấp phát sai lệnh, sai batch, sai UOM hoặc vượt giới hạn.

### 8.3. Sản xuất sang Quality và kho thành phẩm

Production bàn giao sản lượng, tiêu hao, scrap, thời gian và kết quả hoàn thành cho Quality/Cost Accounting. Hàng chỉ được chuyển sang stock status phù hợp sau khi có quyết định chất lượng nếu quy trình yêu cầu.

Quality bàn giao quyết định Accepted/Rejected/Blocked cùng kết quả kiểm tra, batch và số lượng cho kho thành phẩm. Kho chỉ đưa hàng vào vị trí/trạng thái được phép xuất bán hoặc sử dụng tiếp.

Kiểm thử cần đảm bảo:

- Số lượng hoàn thành và scrap được ghi nhận riêng.
- Batch/serial và traceability không bị mất.
- Hàng chờ kiểm tra không bị xem là unrestricted.
- Quyết định chất lượng đến đúng lệnh và lô.
- Hàng rejected không tự động trở thành tồn khả dụng.

## 9. Điểm bàn giao trong Record-to-Report

### 9.1. Subledger sang General Ledger

AR, AP, Inventory, Fixed Assets và các phân hệ khác bàn giao bút toán hoặc dữ liệu tổng hợp sang GL. Kế toán tổng hợp cần kiểm tra:

- Kỳ kế toán và trạng thái posting.
- Company code, account determination và dimensions.
- Tổng Nợ/Có và tài khoản kiểm soát.
- Source document, subledger reference và posting ID.
- Bản ghi lỗi, bị giữ hoặc chưa chuyển.

Không coi interface trả thành công là mọi bút toán đã được ghi sổ. Cần đối chiếu số lượng, tổng giá trị và trạng thái từng batch.

### 9.2. Kế toán phân hệ sang kế toán tổng hợp

Kế toán phân hệ chịu trách nhiệm số liệu chi tiết thuộc miền của mình; GL owner chịu trách nhiệm tổng hợp, mapping tài khoản và kiểm soát kỳ. Nếu chênh lệch, cần xác định lỗi ở nguồn, mapping, account determination, interface hay bút toán trực tiếp.

### 9.3. GL sang báo cáo quản trị và tài chính

GL bàn giao số dư, phát sinh, mapping chỉ tiêu và trạng thái close cho nhóm báo cáo/controlling. Báo cáo phải giữ được lineage từ chỉ tiêu tổng đến tài khoản và chứng từ, đồng thời tuân thủ phạm vi dữ liệu theo vai trò/pháp nhân.

Báo cáo chưa được xác nhận không nên được phát hành như số liệu cuối cùng. Cần phân biệt draft, preliminary, reviewed và approved.

### 9.4. Đóng kỳ

Các phân hệ bàn giao checklist hoàn tất cho Finance Controller: subledger reconciliation, accrual, inventory valuation, depreciation, intercompany, bank reconciliation và các ngoại lệ còn mở. Controller chỉ đóng kỳ khi điều kiện được xác nhận hoặc có ngoại lệ được phê duyệt theo chính sách.

## 10. Xác định tiêu chí chấp nhận và từ chối

### 10.1. Tiêu chí chấp nhận

Một gói bàn giao có thể được chấp nhận khi:

- Đúng người gửi và có thẩm quyền.
- Đúng người nhận và đúng phạm vi tổ chức.
- Đủ dữ liệu/chứng từ bắt buộc.
- Khóa nguồn/đích và phiên bản có thể truy vết.
- Trạng thái nguồn cho phép chuyển bước.
- Dữ liệu qua validation kỹ thuật và nghiệp vụ.
- Không trùng với gói đã xử lý.
- Thời điểm và SLA phù hợp.
- Các phê duyệt/kiểm soát trước đó đã hoàn tất.

### 10.2. Tiêu chí từ chối

Từ chối hoặc yêu cầu bổ sung khi:

- Thiếu trường hoặc chứng từ bắt buộc.
- Sai mã đối tác, vật tư, pháp nhân, plant, UOM hoặc currency.
- Trạng thái nguồn chưa đủ điều kiện.
- Không có phê duyệt hoặc quyền của người gửi.
- Dữ liệu trùng hoặc xung đột với phiên bản mới hơn.
- Giá trị/số lượng không khớp chứng từ nguồn.
- Không thể xác định owner hoặc tham chiếu.
- Đã quá hạn hoặc không còn hiệu lực.

Từ chối phải có reason code, mô tả, owner xử lý, thời điểm và hạn phản hồi. Không dùng trạng thái chung “Error” mà không cho biết bước nào cần sửa.

### 10.3. Partial acceptance

Nếu một gói có nhiều dòng, có thể cho phép chấp nhận một phần khi quy trình và hệ thống hỗ trợ. Khi đó phải xác định:

- Dòng nào được chấp nhận và dòng nào bị từ chối.
- Tổng số lượng/giá trị của từng nhóm.
- Trạng thái của phần còn lại.
- Có được tiếp tục xử lý các dòng hợp lệ không.
- Cách gửi lại phần lỗi mà không nhân bản phần đã nhận.

Không dùng partial acceptance nếu các dòng phụ thuộc lẫn nhau hoặc việc tách làm thay đổi ý nghĩa nghiệp vụ. Trong trường hợp đó, phải từ chối cả gói hoặc giữ pending theo quy tắc.

## 11. Xử lý ngoại lệ, tranh chấp và escalation

### 11.1. Quy trình exception

1. Bên nhận ghi nhận lý do reject/hold và mã tham chiếu.
2. Hệ thống gán owner theo loại lỗi: sender, receiver, data owner, integration hoặc process owner.
3. Bên giao xác minh dữ liệu nguồn và bổ sung/sửa đúng thẩm quyền.
4. Bên nhận kiểm tra lại gói mới hoặc phiên bản đã sửa.
5. Nếu tranh chấp về quy tắc nghiệp vụ, process owner quyết định theo policy đã duyệt.
6. Nếu quá SLA, chuyển escalation owner.
7. Lưu kết quả, thời điểm và nguyên nhân gốc để ngăn tái diễn.

### 11.2. Không sửa ngược dữ liệu nguồn tùy tiện

Nếu bên nhận phát hiện sai dữ liệu, không nên tự sửa master/source document mà không có quyền và audit trail. Bên nhận trả lỗi về owner dữ liệu; nếu cần correction khẩn cấp, thực hiện theo workflow thay đổi có phê duyệt và ghi rõ giá trị trước/sau.

### 11.3. Timeout và bàn giao bất đồng bộ

Với event/API/message queue:

- Phân biệt technical ACK với business acceptance.
- Mỗi message có message ID, correlation ID và business key.
- Retry phải idempotent.
- Bên nhận trả trạng thái Accepted/Rejected/Processing/Completed theo contract.
- Message lỗi có dead-letter/quarantine và owner.
- Reconciliation phát hiện message gửi nhưng chưa có kết quả cuối.

Nếu sender không nhận ACK, không được tự gửi lại giao dịch tạo hiệu ứng tài chính/kho nếu chưa có idempotency hoặc tra cứu trạng thái gốc.

### 11.4. Escalation

Escalation matrix nên quy định:

- Sự cố loại nào chuyển đến process owner, IT lead, Finance, Security hoặc PMO.
- Thời điểm chuyển cấp khi vượt SLA.
- Người có quyền quyết định dừng quy trình hoặc dùng workaround.
- Người có quyền chấp nhận rủi ro và điều kiện phê duyệt.
- Kênh liên lạc trong giờ làm việc và ngoài giờ.

Không để hai phòng ban tự thỏa thuận bỏ qua kiểm soát để xử lý nhanh nếu thay đổi ảnh hưởng đến dữ liệu, tài chính hoặc tuân thủ.

## 12. Kiểm thử điểm bàn giao đầu-cuối

### 12.1. Xây dựng test scenario

Mỗi test scenario cần:

- Mã scenario và quy trình đầu-cuối.
- Điểm bắt đầu và trạng thái kết thúc mong đợi.
- Vai trò/phòng ban tham gia.
- Dữ liệu đầu vào và điều kiện trước.
- Các bước tại từng lane/phòng ban.
- Gói bàn giao và khóa tham chiếu.
- Tiêu chí Accept/Reject.
- Thời gian/SLA và hành vi timeout.
- Kết quả mong đợi ở các hệ thống liên quan.
- Bằng chứng và người xác nhận.

### 12.2. Các nhóm test

| Nhóm kiểm thử | Mục tiêu |
|---|---|
| Happy path | Bàn giao đầy đủ, đúng thứ tự và hoàn tất đầu-cuối. |
| Missing data | Thiếu trường/chứng từ phải bị phát hiện ở đúng điểm. |
| Invalid reference | Mã đối tác, vật tư, plant, UOM hoặc account không hợp lệ. |
| Unauthorized sender/receiver | Người không có quyền không thể gửi, nhận hoặc chấp nhận. |
| Reject/return | Lỗi có reason code, owner và đường sửa rõ ràng. |
| Partial acceptance | Chỉ phần hợp lệ được xử lý, không mất/trùng phần còn lại. |
| Duplicate/retry | Gửi lặp không tạo giao dịch hoặc công việc trùng. |
| Out-of-order | Bàn giao đến sai thứ tự được giữ/chặn đúng cách. |
| Timeout/late response | Quá hạn được phát hiện, không tự kết luận hoàn tất. |
| Volume/performance | Hàng đợi và SLA đáp ứng khối lượng dự kiến. |
| Security/SoD | Người giao, nhận, duyệt đúng quyền và phân tách nhiệm vụ. |
| Reconciliation | Số lượng, giá trị, trạng thái và khóa khớp giữa các bước. |

### 12.3. Kiểm thử vai trò và quyền

Kiểm thử bằng danh tính thực tế hoặc persona được cấu hình:

- Bên giao có quyền phát hành đúng loại chứng từ.
- Bên nhận có quyền xem và chấp nhận đúng phạm vi.
- Người không liên quan không xem được dữ liệu.
- Người tạo không tự duyệt nếu SoD yêu cầu phân tách.
- Người thay thế chỉ có quyền trong thời hạn ủy quyền.
- Đối tác chỉ truy cập môi trường và đối tượng được cấp.

Kiểm thử cả giao diện, API, batch, report và log. Không chỉ xác nhận nút bấm bị ẩn.

### 12.4. Kiểm thử SLA và hàng đợi

Đo:

- Thời gian từ trigger đến submit.
- Thời gian từ submit đến receive/ACK.
- Thời gian từ receive đến accept/reject.
- Thời gian xử lý của bên nhận.
- Thời gian exception được giải quyết.
- Số gói pending và tuổi của gói lâu nhất.

Phải thống nhất đồng hồ bắt đầu/kết thúc, múi giờ, lịch làm việc, ngày nghỉ và điều kiện tạm dừng SLA. Một message trong queue cuối tuần có thể được xử lý theo lịch khác với yêu cầu thanh toán khẩn cấp.

## 13. Bằng chứng xác nhận và sign-off

### 13.1. Bằng chứng tối thiểu

- Handoff ID, process ID, source/target document key.
- Người gửi, người nhận, role và đơn vị.
- Trigger, preconditions và thời điểm phát hành.
- Payload/file/chứng từ và version đã mask phù hợp.
- Kết quả validation và reason code.
- ACK/Accept/Reject và người xác nhận.
- Thời gian xử lý và SLA.
- Trạng thái cuối, posting/reference downstream.
- Kết quả reconciliation.
- Exception, workaround, approval và escalation nếu có.

### 13.2. Sign-off theo vai trò

| Người xác nhận | Phạm vi xác nhận |
|---|---|
| Sender/process team | Đầu vào đúng, đủ và đã qua kiểm soát phía giao. |
| Receiver/process team | Đã nhận, kiểm tra và chấp nhận hoặc từ chối theo tiêu chí. |
| Data owner | Mã, định nghĩa, quan hệ và chất lượng dữ liệu đúng. |
| Integration/IT owner | Message, mapping, retry, log và trạng thái hệ thống đúng. |
| Process owner | Chuỗi bàn giao đạt kết quả nghiệp vụ đầu-cuối. |
| QA/Test lead | Scenario, evidence, defect và retest được quản lý đầy đủ. |

Sign-off phải gắn với phiên bản quy trình, môi trường, dữ liệu test, ngày kiểm thử và ngoại lệ còn tồn tại. Không dùng một chữ ký chung để thay cho xác nhận của mọi miền.

### 13.3. Điều kiện đóng một test scenario

Scenario chỉ đạt khi:

- Tất cả handoff trong luồng có sender/receiver rõ.
- Mỗi gói đạt tiêu chí acceptance.
- Không có mất, trùng hoặc sai thứ tự ngoài quy tắc.
- Trạng thái giữa hệ thống và phòng ban nhất quán.
- Ngoại lệ được xử lý và đối soát.
- SLA hoặc thời gian mục tiêu đạt, hoặc ngoại lệ được chấp nhận.
- Bằng chứng đầy đủ và owner ký xác nhận.

## 14. Quản trị điểm bàn giao sau go-live

### 14.1. Handoff register

Doanh nghiệp nên duy trì danh mục điểm bàn giao:

| Trường quản trị | Nội dung |
|---|---|
| Handoff ID/name | Mã và tên điểm bàn giao. |
| End-to-end process | P2P, O2C, Plan-to-Produce, Record-to-Report hoặc quy trình khác. |
| Sender/receiver | Phòng ban, vai trò và hệ thống. |
| Trigger/input/output | Sự kiện, gói dữ liệu và kết quả. |
| Acceptance/exception | Điều kiện nhận và đường xử lý lỗi. |
| Owner/RACI | Process owner, sender, receiver và người thay thế. |
| SLA/calendar | Mốc thời gian và lịch làm việc. |
| Interface/control | API, workflow, batch, queue và kiểm soát liên quan. |
| Evidence/report | Log, dashboard, reconciliation và sign-off. |
| Version/effective date | Phiên bản và thời điểm hiệu lực. |

### 14.2. Quản lý thay đổi

Khi thay đổi phòng ban, vai trò, tổ chức, interface hoặc quy tắc nghiệp vụ:

- Đánh giá điểm bàn giao bị ảnh hưởng.
- Cập nhật sender/receiver, RACI và owner.
- Kiểm tra quyền truy cập và SoD.
- Cập nhật schema, mapping, workflow và acceptance criteria.
- Regression các quy trình đầu-cuối phụ thuộc.
- Thông báo và đào tạo người dùng.
- Cập nhật runbook và escalation matrix.

Không để thay đổi sơ đồ tổ chức làm hỏng workflow mà không có người nhận việc hoặc phê duyệt.

### 14.3. Theo dõi hiệu quả bàn giao

Dashboard vận hành nên thể hiện:

- Số handoff phát sinh, accepted, rejected và pending.
- Tỷ lệ acceptance lần đầu.
- Thời gian từ submit đến accept.
- Số lượng và tuổi exception.
- Tỷ lệ bàn giao quá SLA.
- Số giao dịch trùng hoặc thiếu.
- Số chênh lệch reconciliation.
- Số lần trả lại giữa cùng hai phòng ban.
- Defect/interface incident liên quan.

Theo dõi xu hướng theo quy trình, pháp nhân, plant và sender/receiver để tìm điểm nghẽn. Không dùng tỷ lệ reject thấp làm mục tiêu nếu điều đó khiến bên nhận chấp nhận dữ liệu không đạt.

## 15. KPI và tiêu chí cải tiến

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| First-pass acceptance rate | Gói được chấp nhận lần đầu / tổng gói gửi. | Đo chất lượng chuẩn bị và tiêu chí đầu vào. |
| Handoff cycle time | Thời gian từ submit đến accept/completed theo định nghĩa. | Đo tốc độ chuyển giao. |
| SLA compliance | Bàn giao xử lý trong SLA / tổng bàn giao đến hạn. | Đo mức đáp ứng cam kết. |
| Rejection rate by reason | Tỷ lệ reject theo reason code. | Tìm lỗi dữ liệu, quy trình hoặc đào tạo. |
| Pending aging | Tuổi của gói chưa được accept/close. | Phát hiện công việc bị treo. |
| Rework rate | Số gói phải sửa/gửi lại / tổng gói. | Đo chi phí làm lại. |
| Duplicate handoff count | Số gói hoặc giao dịch bị xử lý trùng. | Theo dõi tính idempotent và kiểm soát. |
| Reconciliation pass rate | Gói khớp khóa, số lượng, giá trị và trạng thái / tổng gói cần đối soát. | Đo tính toàn vẹn đầu-cuối. |
| Unowned exception count | Ngoại lệ không có owner hoặc quá hạn chưa escalation. | Đo lỗ hổng trách nhiệm. |
| Cross-functional defect recurrence | Lỗi lặp lại ở cùng handoff/root cause. | Đánh giá hiệu quả cải tiến. |

Mỗi KPI cần có định nghĩa tử số/mẫu số, nguồn dữ liệu, lịch đo, owner và hành động khi vượt ngưỡng. Tỷ lệ cao/thấp phải được giải thích theo độ phức tạp và mức rủi ro của từng quy trình.

## 16. Ví dụ xuyên suốt: bàn giao PO, nhận hàng và hóa đơn

### 16.1. Bối cảnh

Một công ty mua 100 BOX vật tư từ nhà cung cấp. UOM cơ sở là EA và hệ số được duyệt là 1 BOX = 12 EA. PO đã được phê duyệt và phát hành. Hàng được giao thành hai đợt: lần đầu 60 BOX, lần sau 40 BOX. Kho cần ghi nhận số lượng thực nhận; AP chỉ xử lý hóa đơn theo số lượng và chứng từ hợp lệ.

### 16.2. Các điểm bàn giao

| Bước | Bên giao → bên nhận | Gói bàn giao | Tiêu chí chấp nhận |
|---|---|---|---|
| 1 | Yêu cầu mua → Mua hàng | PR đã duyệt, vật tư, số lượng, UOM, ngày cần, plant/cost center. | Đủ phê duyệt, ngân sách và thông số. |
| 2 | Mua hàng → Kho | PO phát hành, supplier, material, 100 BOX, UOM, lịch giao, plant/kho. | PO hợp lệ, kho nhận đúng tham chiếu và có thể chuẩn bị. |
| 3 | Kho → Mua hàng | Receipt lần 1: 60 BOX, batch và vị trí. | Số lượng thực nhận được ghi nhận đúng; còn mở 40 BOX. |
| 4 | Kho → Mua hàng | Receipt lần 2: 40 BOX. | Tổng nhận đủ 100 BOX; không trùng receipt. |
| 5 | Kho/Quality → AP | Tổng receipt, trạng thái chất lượng, chứng từ nhận. | Hàng đủ điều kiện đối chiếu hóa đơn. |
| 6 | AP → GL | Invoice được kiểm tra, số tiền và posting reference. | Bút toán đúng kỳ, tài khoản và công nợ. |

### 16.3. Đối chiếu số lượng

Hệ số quy đổi:

\[
100\ \text{BOX}\times12=1.200\ \text{EA}
\]

Lần nhận đầu:

\[
60\ \text{BOX}\times12=720\ \text{EA}
\]

Lần nhận thứ hai:

\[
40\ \text{BOX}\times12=480\ \text{EA}
\]

Tổng:

\[
720+480=1.200\ \text{EA}
\]

Kho và mua hàng phải đối chiếu tổng nhận theo PO/line, không chỉ cộng số lượng ở màn hình. AP kiểm tra hóa đơn theo số lượng đủ điều kiện và trạng thái chất lượng; nếu có hàng bị giữ, phần đó phải được xử lý theo rule trước khi chấp nhận.

### 16.4. Kiểm thử ngoại lệ

- PO chưa release nhưng kho nhận được message: phải reject/hold.
- Một receipt 60 BOX được gửi lặp: không tăng tồn kho lần hai.
- Receipt thiếu batch khi vật tư yêu cầu quản lý batch: reject/hold có reason code.
- UOM bị gửi là EA nhưng số lượng vẫn là 60: validation phải phát hiện sai ý nghĩa hoặc không khớp chứng từ.
- Receipt lần hai đến trước lần đầu: kiểm tra sequence/trạng thái; không kết luận tổng nhận đủ khi thiếu tham chiếu.
- Hóa đơn đến trước khi receipt đủ: AP giữ pending hoặc xử lý theo chính sách partial invoice được phê duyệt.

### 16.5. Xác nhận trách nhiệm

- Mua hàng xác nhận PO, điều khoản và phiên bản gửi kho.
- Kho xác nhận số lượng thực nhận, batch, vị trí và trạng thái.
- Quality xác nhận trạng thái chất lượng nếu có.
- AP xác nhận hóa đơn, PO/receipt và công nợ.
- GL owner xác nhận posting và đối soát.
- P2P process owner xác nhận toàn chuỗi đạt và ngoại lệ đã đóng.

## 17. Sai lầm thường gặp khi bàn giao liên phòng ban

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ ghi “đã gửi” là hoàn tất. | Không biết bên nhận đã nhận và chấp nhận chưa. | Phân biệt Submitted, Received, Accepted và Completed. |
| Không xác định owner đầu-cuối. | Các phòng ban đẩy lỗi cho nhau. | Chỉ định process owner và RACI cho từng handoff. |
| Bên nhận sửa dữ liệu nguồn tùy tiện. | Mất dấu nguyên nhân và trách nhiệm. | Trả lỗi về data owner, dùng workflow correction. |
| Thiếu tiêu chí acceptance. | Mỗi phòng ban hiểu “đủ” theo cách khác nhau. | Định nghĩa trường, chứng từ, trạng thái và điều kiện đo được. |
| ACK kỹ thuật được hiểu là hoàn tất nghiệp vụ. | Giao dịch chưa xử lý vẫn được coi là thành công. | ACK theo cấp; có business status và reconciliation. |
| Không quản lý partial acceptance. | Dòng hợp lệ bị gửi lại hoặc dòng lỗi bị bỏ sót. | Theo dõi từng dòng và trạng thái phần còn lại. |
| Không có SLA và escalation. | Handoff nằm trong queue vô thời hạn. | SLA, aging alert và escalation owner. |
| Không kiểm thử role/SoD. | Người sai quyền có thể giao, nhận hoặc tự duyệt. | Test persona, quyền và xung đột maker-checker. |
| Không đối chiếu số lượng/giá trị. | Mất, trùng hoặc sai dữ liệu giữa các bước. | Reconciliation theo business key và control totals. |
| Kiểm thử riêng từng module. | Lỗi tại ranh giới phòng ban không được phát hiện. | E2E scenario qua các lane và hệ thống. |

## 18. Checklist và bài tập áp dụng

### 18.1. Checklist thiết kế handoff

- [ ] Có Handoff ID, quy trình đầu-cuối và trigger rõ ràng.
- [ ] Sender, receiver, process owner và người thay thế được chỉ định.
- [ ] RACI có một A cho mỗi hoạt động.
- [ ] Input package, khóa tham chiếu và phiên bản được mô tả.
- [ ] Preconditions và validation phía giao/nhận được xác định.
- [ ] Acceptance criteria đo được và có bằng chứng.
- [ ] Received, Accepted, Processing, Completed và Rejected được phân biệt.
- [ ] Ownership boundary và trách nhiệm dữ liệu nguồn được ghi rõ.
- [ ] SLA, lịch làm việc, timeout và escalation có quy định.
- [ ] Exception, partial acceptance, retry và duplicate có cách xử lý.
- [ ] Quyền, SoD và phạm vi tổ chức được kiểm tra.
- [ ] Có log, reconciliation và sign-off.
- [ ] Thay đổi tổ chức/interface có quy trình cập nhật handoff register.

### 18.2. Checklist kiểm thử

- [ ] Happy path đầu-cuối qua tất cả phòng ban.
- [ ] Thiếu trường, chứng từ và phê duyệt.
- [ ] Mã tham chiếu, UOM, currency và tổ chức không hợp lệ.
- [ ] Người gửi/người nhận không đủ quyền.
- [ ] Reject/return và sửa lại có owner.
- [ ] Partial acceptance và gửi lại phần lỗi.
- [ ] Duplicate, retry, timeout và message đến sai thứ tự.
- [ ] SLA, queue aging và escalation.
- [ ] Reconciliation số lượng, giá trị, trạng thái và khóa.
- [ ] Bằng chứng và sign-off của sender, receiver, data owner và process owner.

### 18.3. Bài tập

Một doanh nghiệp triển khai ERP cho quy trình mua hàng đến thanh toán. Trong SIT, nhóm kiểm thử ghi nhận:

1. Mua hàng phát hành PO cho kho nhưng WMS chỉ nhận ACK kỹ thuật; không có trạng thái Accepted từ kho.
2. Kho ghi nhận 60 BOX, nhưng thông điệp receipt bị gửi lặp làm ERP tăng tồn kho hai lần.
3. Quality đã giữ một phần hàng để kiểm tra nhưng AP vẫn nhận hóa đơn như toàn bộ hàng đã được chấp nhận.
4. AP từ chối hóa đơn nhưng không có reason code hoặc owner xử lý.
5. Không có process owner chịu trách nhiệm theo dõi từ PO đến thanh toán.

Hãy trả lời:

1. Xác định các điểm bàn giao và sender/receiver tương ứng.
2. Đề xuất trạng thái và tiêu chí để phân biệt Received, Accepted và Completed ở bước PO-to-Warehouse.
3. Ai chịu trách nhiệm về PO, số lượng thực nhận, trạng thái chất lượng và điều kiện hóa đơn?
4. Xử lý receipt gửi lặp như thế nào để không tăng tồn kho hai lần?
5. AP cần nhận những dữ liệu/bằng chứng nào trước khi chấp nhận hóa đơn?
6. Thiết kế reason code, owner và escalation cho hóa đơn bị trả.
7. Ai là process owner và cần ký xác nhận những gì trước khi kết thúc SIT?

### 18.4. Gợi ý tự đối chiếu

1. Các handoff chính: yêu cầu mua sang mua hàng; PO sang kho; receipt/quality result sang mua hàng và AP; invoice sang AP; payment instruction sang Treasury/ngân hàng; posting sang GL. Mỗi điểm cần sender, receiver và owner rõ.
2. Received là WMS đã nhận message; Accepted là PO hợp lệ và kho nhận trách nhiệm chuẩn bị; Completed chỉ khi bước nhận hàng liên quan đã được thực hiện và có receipt/reference. ACK kỹ thuật không được map thành Accepted.
3. Mua hàng chịu trách nhiệm PO và điều khoản; kho chịu trách nhiệm số lượng thực nhận; Quality chịu trách nhiệm quyết định chất lượng; AP chịu trách nhiệm kiểm tra hóa đơn và công nợ; P2P owner chịu trách nhiệm kết quả đầu-cuối.
4. Dùng receipt ID/business key và idempotency key; cùng receipt event/payload được gửi lại phải trả trạng thái đã xử lý, không tạo material document hoặc posting mới. Đối chiếu số lượng và log trước khi correction.
5. AP cần PO/line, supplier, invoice, receipt, quantity/UOM, batch nếu có, trạng thái Quality, số tiền/currency, thuế, điều khoản, posting period và các phê duyệt cần thiết. Hàng bị giữ phải được xử lý theo chính sách, không mặc định là accepted.
6. Reason code ví dụ: missing reference, quantity mismatch, quality hold, invalid supplier, duplicate invoice, tax mismatch. Mỗi reason có owner, SLA, hướng dẫn bổ sung và escalation đến process owner khi quá hạn.
7. P2P process owner chịu trách nhiệm theo dõi chuỗi. Trước khi kết thúc SIT, sender/receiver ký từng handoff, data owner xác nhận dữ liệu, Integration owner xác nhận message/retry, AP/Finance xác nhận đối chiếu và QA xác nhận scenario cùng evidence.

**Điểm cần ghi nhớ:** Kiểm thử liên phòng ban phải xác nhận từng điểm chuyển giao, không chỉ kiểm tra từng phân hệ. Mỗi handoff cần trigger, sender, receiver, input package, acceptance criteria, ownership boundary, SLA, exception path và bằng chứng. Bên giao chịu trách nhiệm về chất lượng đầu ra; bên nhận chịu trách nhiệm kiểm tra và xử lý sau khi chấp nhận; process owner chịu trách nhiệm kết quả đầu-cuối. Chỉ khi trạng thái, dữ liệu, quyền và trách nhiệm được xác nhận xuyên suốt, quy trình ERP mới được coi là hoàn tất.
