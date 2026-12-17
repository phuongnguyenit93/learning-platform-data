# Liên kết khiếu nại với khách hàng, serial number, chứng từ bán và kết quả trả hàng hoặc credit memo

## 1. Mục tiêu và phạm vi

Trong nghiệp vụ SAP, một khiếu nại của khách hàng chỉ thực sự được xử lý khép kín khi doanh nghiệp trả lời được bốn câu hỏi: **ai khiếu nại**, **sản phẩm/đơn vị hàng hóa nào gặp vấn đề**, **giao dịch bán gốc nào tạo ra quyền khiếu nại**, và **doanh nghiệp đã giải quyết ra sao**. Câu trả lời phải được hỗ trợ bởi dữ liệu và chứng từ có thể truy vết, không chỉ bởi ghi chú của nhân viên chăm sóc khách hàng.

Với vai trò **SAP_FUNCTIONAL**, người học cần biết cách cấu hình và kiểm chứng quy trình liên thông giữa bán hàng, dịch vụ khách hàng, logistics/kho, quản lý chất lượng và tài chính. Bài này tập trung vào tình huống hàng có **serial number** (số sê-ri), đồng thời chỉ ra cách đối chiếu dữ liệu chủ, chứng từ bán, nhập hàng trả lại và **credit memo** (chứng từ ghi có cho khách hàng). Tên ứng dụng, màn hình và loại chứng từ cụ thể có thể khác nhau giữa SAP S/4HANA Sales, SAP S/4HANA Service, SAP Service Cloud, quy trình SD/CS truyền thống và các mở rộng của từng doanh nghiệp; các quan hệ kiểm soát dưới đây là nguyên tắc nghiệp vụ chung.

Sau bài học, người học có thể:

- Xác định đúng khách hàng và vai trò đối tác liên quan đến một khiếu nại.
- Truy ngược serial number về sản phẩm, giao hàng và hóa đơn bán gốc ở cấp **dòng chứng từ**.
- Phân biệt trả hàng vật lý, chấp thuận bồi hoàn, phát hành credit memo và hoàn tiền thực tế.
- Đối chiếu số lượng, giá trị, thuế, chứng từ kho và bút toán công nợ trước khi đóng khiếu nại.
- Thiết kế các trường hợp kiểm thử để phát hiện trả hàng sai serial, ghi có trùng hoặc liên kết sai hóa đơn.

## 2. Những đối tượng dữ liệu cần nối với nhau

| Đối tượng | Vai trò trong chuỗi truy vết | Điều phải xác minh |
| --- | --- | --- |
| **Business Partner (BP)/khách hàng** | Chủ thể thực hiện giao dịch và gửi khiếu nại | Mã BP, tên pháp lý, vai trò sold-to/ship-to/bill-to/payer và quan hệ giữa các vai trò |
| **Khiếu nại / service request / complaint** | Ghi nhận sự cố, yêu cầu và trạng thái xử lý | Mã hồ sơ, ngày tiếp nhận, khách hàng, người liên hệ, sản phẩm, serial, nguyên nhân, quyết định, người phê duyệt |
| **Material và serial number** | Nhận diện mẫu sản phẩm và đơn vị hàng hóa cụ thể | Mã material, serial, equipment/technical object nếu sử dụng, trạng thái và lịch sử serial |
| **Sales order** | Cam kết bán gốc | Số chứng từ, dòng hàng, mã khách hàng, material, số lượng, điều kiện giá |
| **Outbound delivery và goods issue** | Bằng chứng giao hàng xuất kho | Số giao hàng, dòng, serial đã thực sự xuất, số lượng và ngày post goods issue |
| **Billing document (hóa đơn bán)** | Cơ sở đối chiếu giá trị và công nợ | Số hóa đơn, dòng, chứng từ tham chiếu, số lượng đã lập hóa đơn, đơn giá, thuế, tiền tệ |
| **Customer return / returns order** | Ghi nhận yêu cầu nhận lại hàng | Tham chiếu bán gốc, vật tư, số lượng, lý do trả, đơn vị hàng/serial được chấp nhận |
| **Returns delivery, goods receipt, kiểm tra chất lượng** | Xác nhận thực tế nhận hàng và quyết định xử lý tồn kho | Serial thực nhận, số lượng thực nhập, ngày nhận, mã tình trạng/chất lượng, hướng xử lý |
| **Credit memo request / credit memo** | Yêu cầu ghi có và chứng từ ghi có đã phát hành | Tham chiếu hóa đơn/đơn trả, số lượng được ghi có, giá trị, thuế, trạng thái phê duyệt và billing |
| **FI-AR accounting document / thanh toán** | Tác động vào công nợ phải thu và tiền | Chứng từ kế toán, tài khoản khách hàng, số tiền, trạng thái đối trừ hoặc hoàn tiền |

**Điểm phân biệt quan trọng:** material mô tả một loại hàng; serial nhận diện một đơn vị hàng thuộc loại đó. Serial có thể không duy nhất trên toàn hệ thống nếu tách khỏi material hoặc phạm vi quản lý serial. Khi truy vết, nên dùng tổ hợp **material + serial**, kiểm tra thêm equipment/technical object và lịch sử chứng từ khi hệ thống yêu cầu. Không kết luận một sản phẩm thuộc về người khiếu nại chỉ vì hồ sơ cùng ghi một serial.

## 3. Chuỗi truy vết đầu cuối

```mermaid
flowchart TD
    C[Hồ sơ khiếu nại] --> BP[BP và vai trò khách hàng]
    C --> SN[Material + serial / equipment]
    BP --> SO[Sales order - dòng bán]
    SN --> D[Outbound delivery + goods issue]
    SO --> D
    D --> I[Billing document - hóa đơn gốc]
    I --> DEC{Quyết định xử lý}
    DEC -->|Nhận lại hàng| R[Returns order]
    R --> GR[Returns delivery + goods receipt]
    GR --> Q[Kiểm tra hàng / quyết định tồn kho]
    Q --> CR[Đề nghị ghi có nếu được duyệt]
    DEC -->|Điều chỉnh giá, không nhận hàng| CR
    DEC -->|Sửa chữa hoặc thay thế| S[Hồ sơ dịch vụ / thay thế]
    CR --> CM[Credit memo đã phát hành]
    CM --> FI[Bút toán FI-AR]
    FI --> CL[Đối trừ công nợ / hoàn tiền nếu áp dụng]
    S --> CLOSE[Đóng khiếu nại]
    CL --> CLOSE
    Q -->|Không ghi có; quyết định khác| CLOSE
```

Sơ đồ diễn tả **quan hệ nghiệp vụ**, không ngụ ý tất cả các loại chứng từ phải tồn tại trong mọi trường hợp hoặc tự động liên kết bằng một trường chuẩn. Ví dụ, khiếu nại có thể nằm trong SAP Service Cloud còn trả hàng và ghi có được thực hiện trong SAP S/4HANA; lúc đó cần kiểm chứng mã tham chiếu hoặc ánh xạ qua tích hợp. Trong quy trình trả hàng nâng cao, quyết định hoàn tiền có thể được quản lý theo logic và trạng thái riêng của giải pháp trả hàng.

Một tuyến kiểm tra điển hình là:

`Complaint → BP → material + serial → outbound delivery item → sales order item → billing item → returns order/receipt → credit memo item → FI document`.

**Dòng chứng từ** là đơn vị đối chiếu tối thiểu. Một hóa đơn có thể chứa nhiều sản phẩm, một dòng bán có thể giao nhiều đợt, và một dòng hóa đơn có thể bao gồm nhiều đơn vị serial. Chỉ nối theo số chứng từ ở cấp đầu chứng từ (header) có nguy cơ quy sai sản phẩm hoặc ghi có quá số lượng.

## 4. Quy trình thực hiện và các điểm kiểm soát

### Bước 1 — Tiếp nhận khiếu nại và xác thực khách hàng

Nhân viên dịch vụ tạo hồ sơ khiếu nại, nhập mô tả lỗi, ngày phát hiện, kênh tiếp nhận, người liên hệ và bằng chứng (ảnh, biên bản, kết quả chẩn đoán). Tại đây cần chọn BP theo dữ liệu chủ, tránh tạo một khách hàng mới chỉ vì tên hiển thị khác cách viết.

Kiểm tra các vai trò đối tác: **sold-to** là bên đặt mua, **ship-to** là nơi nhận hàng, **bill-to** là bên nhận hóa đơn, **payer** là bên chịu trách nhiệm thanh toán. Các vai trò này có thể khác nhau. Khiếu nại do chi nhánh hoặc người sử dụng cuối gửi không tự động chứng minh chi nhánh là chủ thể được ghi có. Phải xác định bên có quyền trả hàng/nhận credit memo theo chính sách và chứng từ gốc, đồng thời giữ thông tin người sử dụng thực tế trong hồ sơ dịch vụ.

Đầu ra cần có: mã khiếu nại, BP liên quan, đầu mối liên hệ, material/serial (nếu xác định được), mức độ ảnh hưởng và trạng thái đang xác minh.

### Bước 2 — Xác nhận giao dịch bán gốc

Tìm sales order và dòng hàng, sau đó lần theo **document flow** tới outbound delivery đã xuất kho và billing document tương ứng. Chỉ xem đơn đặt hàng là chưa đủ, vì một đơn có thể bị hủy, giao thiếu, chưa lập hóa đơn hoặc giao cho bên nhận khác.

Đối chiếu tối thiểu:

1. Material và số lượng ở sales order item, delivery item và billing item.
2. Trạng thái post goods issue và bằng chứng hàng đã rời kho.
3. Serial đã gán cho đơn vị hàng thực giao, nếu áp dụng theo serial number profile/quy trình quản lý serial.
4. Giá trị đã lập hóa đơn, tiền tệ, thuế, các lần điều chỉnh trước đó và khách hàng thanh toán.
5. Quan hệ tham chiếu giữa từng dòng hóa đơn và chứng từ giao/bán tương ứng.

Nếu sản phẩm được mua qua đại lý hoặc giao thẳng, có nhiều đợt giao hay nhiều hóa đơn, cần ghi rõ **căn cứ xác định hóa đơn hợp lệ cho yêu cầu hiện tại**; không tự chọn hóa đơn có tên khách hàng giống nhất.

### Bước 3 — Xác minh serial và điều kiện xử lý

Tra cứu material + serial trong hồ sơ serial/equipment và lịch sử chứng từ liên quan. Tùy cấu hình, serial có thể được ghi nhận tại thời điểm giao hàng, xuất kho hoặc tại đối tượng kỹ thuật và tích hợp dịch vụ. Kiểm tra serial khách cung cấp có trùng với đơn vị hàng đã giao, có bị nhập sai ký tự, chuyển giao, trả trước đó hoặc được thay thế bằng serial khác không.

Nối hồ sơ khiếu nại tới đúng **serial của đơn vị lỗi** và giữ đường dẫn tới delivery item/hóa đơn nguồn. Xác định chính sách bảo hành, thời hạn đổi trả, bằng chứng kiểm tra và lý do từ chối/chấp thuận. Điều kiện bảo hành không thể suy ra chỉ từ ngày khiếu nại: phải xét ngày bắt đầu bảo hành theo chính sách, ngày bán/giao hoặc kích hoạt nếu được áp dụng, và lịch sử sửa chữa/thay thế.

### Bước 4 — Phân loại phương án giải quyết

| Phương án | Khi nào phù hợp | Kết quả cần truy vết |
| --- | --- | --- |
| **Sửa chữa tại chỗ / bảo hành** | Có thể khắc phục lỗi, khách giữ thiết bị | Service order/confirmation, vật tư và công việc, nghiệm thu; không mặc định có hàng trả hoặc credit memo |
| **Thay thế hàng** | Quyết định cấp đơn vị khác cho khách | Chứng từ thu hồi (nếu có), giao hàng thay thế, serial cũ và serial mới, chính sách hạch toán |
| **Trả hàng và ghi có** | Khách trả sản phẩm, doanh nghiệp chấp nhận giảm khoản phải thu | Returns order, receipt thực tế, quyết định kiểm tra, credit memo và FI-AR |
| **Ghi có không nhận hàng** | Giảm giá hoặc bồi hoàn thương mại được duyệt | Lý do, phê duyệt, tham chiếu hóa đơn, credit memo và FI-AR; không tạo goods receipt giả |
| **Từ chối yêu cầu** | Không thỏa điều kiện hoặc không đủ bằng chứng | Lý do có kiểm chứng, thông báo khách, trạng thái đóng có kiểm soát; không phát hành credit memo |

### Bước 5 — Kiểm chứng việc trả hàng vật lý

Khi chấp thuận nhận lại hàng, tạo returns order tham chiếu giao dịch bán gốc theo quy trình đang áp dụng. Kiểm soát lượng yêu cầu trả với lượng đã giao/lập hóa đơn và lượng đã trả hoặc ghi có trước đó. Tại kho, ghi nhận **hàng thực nhận**, đối chiếu material + serial, tình trạng sản phẩm và ngày goods receipt. Trạng thái “đã tạo đơn trả” khác hoàn toàn “đã nhập kho hàng trả”.

Nếu có kiểm tra chất lượng, lưu kết quả kiểm định, phân loại đạt/không đạt và quyết định: tái nhập hàng bán được, chuyển vào hàng bị chặn, sửa chữa, phế phẩm hoặc xử lý khác. Chứng từ luân chuyển tồn kho và giá trị hàng tồn/giá vốn tùy cấu hình định giá, movement type và quy trình trả hàng; **giá trị nhập kho hàng trả không mặc định bằng số tiền ghi có cho khách**.

### Bước 6 — Phát hành credit memo và đối chiếu tài chính

**Credit memo request** (nếu quy trình sử dụng) là yêu cầu hoặc căn cứ phê duyệt ghi có; chưa đồng nghĩa với việc đã giảm công nợ. Chỉ khi **credit memo billing** được phát hành và ghi nhận kế toán hợp lệ thì mới có tác động FI-AR tương ứng. Hãy kiểm tra tài liệu kế toán liên kết, tình trạng hủy, khóa, lỗi chuyển sổ và dữ liệu thuế.

Phép đối chiếu cơ bản cho một dòng hàng:

`Số lượng được ghi có ròng ≤ số lượng hợp lệ đã lập hóa đơn − số lượng đã ghi có trước đó`

Trong phép kiểm soát này, “ghi có ròng” phải xử lý cả chứng từ hủy/đảo và các lần điều chỉnh theo chính sách; một quy trình có thể cho phép ghi có giá trị không gắn với số lượng (ví dụ giảm giá), khi đó phải kiểm soát theo **giá trị được duyệt** thay vì áp dụng máy móc bất đẳng thức số lượng. Kiểm tra đơn giá, chiết khấu, tiền tệ, tỷ giá, thuế, phí vận chuyển và các điều chỉnh phát sinh.

Bút toán minh họa khi giảm giá trị bán và công nợ (tên tài khoản thực tế phụ thuộc cấu hình):

| Nợ/Có | Nhóm tài khoản | Ý nghĩa |
| --- | --- | --- |
| Nợ | Doanh thu hàng bán bị trả lại / điều chỉnh doanh thu | Giảm doanh thu ròng |
| Nợ | Thuế đầu ra phải điều chỉnh, nếu phù hợp quy định và cấu hình | Phản ánh điều chỉnh thuế trên credit memo |
| Có | Công nợ phải thu của khách hàng (FI-AR) | Giảm số khách còn phải trả hoặc tạo số dư có cho khách |

Đây là **bút toán minh họa về bản chất nghiệp vụ**, không phải quy tắc định khoản bất biến cho mọi sơ đồ tài khoản. Khi hóa đơn đã được thanh toán, credit memo có thể làm phát sinh số dư có, khoản bù trừ hoặc yêu cầu hoàn tiền riêng; **đã phát hành credit memo không đồng nghĩa đã chuyển tiền trả khách**. Hoạt động hoàn tiền/clearing phải được kiểm tra riêng nếu là cam kết với khách.

### Bước 7 — Đóng khiếu nại theo bằng chứng

Trạng thái “Resolved/Closed” cần phản ánh đúng kết quả đã duyệt: sửa chữa hoàn tất, hàng thay thế đã giao, trả hàng đã nhận, credit memo đã được ghi nhận hoặc yêu cầu bị từ chối có giải thích. Hồ sơ phải giữ được mã chứng từ và người thực hiện/duyệt, thời điểm kết quả và thông tin phản hồi khách. Nếu còn lỗi tích hợp sang FI, đang chờ kiểm định hoặc chưa hoàn tiền theo thỏa thuận, không nên đánh dấu phần nghĩa vụ liên quan là đã hoàn tất.

## 5. Ví dụ thực hành: trả lại một trong hai thiết bị có serial

**Dữ liệu giả lập phục vụ học tập** (đơn vị tiền tệ VND; giả định thuế suất 10% chỉ để tính số):

| Trường | Giá trị |
| --- | --- |
| Khách hàng sold-to / payer | `BP-KH1001` / `BP-KH1001` |
| Material | `PUMP-P100` — máy bơm công nghiệp |
| Sales order | `SO-47123`, item `10`, số lượng **2** |
| Outbound delivery | `DL-58123`, item `10`, goods issue ngày **15/09/2026** |
| Serial đã giao | `SN-P100-0041` và `SN-P100-0042` |
| Hóa đơn gốc | `INV-54021`, item `10`, ngày **16/09/2026** |
| Đơn giá trước thuế | **12.000.000 VND/thiết bị** |
| Khiếu nại | `CMP-0091`, ngày **02/10/2026**, lỗi ở `SN-P100-0042` |
| Returns order / hàng nhận trả | `RET-71031`, item `10` / `RD-68011`, nhận ngày **04/10/2026**, đúng **1** thiết bị |
| Kết quả kiểm tra | Ngày **05/10/2026** xác nhận lỗi kỹ thuật và duyệt ghi có một thiết bị |
| Credit memo | `CM-90031`, item `10`, ngày **06/10/2026**, đã ghi sổ FI-AR theo giả định ví dụ |

Khi tiếp nhận `CMP-0091`, nhân viên chọn `BP-KH1001`, nhập `PUMP-P100` + `SN-P100-0042` và tìm thấy serial trong lịch sử xuất kho của `DL-58123/10`. Dòng giao hàng này dẫn về `SO-47123/10` và `INV-54021/10`. Vì hóa đơn có **hai** serial nhưng chỉ **một** thiết bị lỗi, yêu cầu trả và credit memo phải phản ánh đúng một đơn vị; `SN-P100-0041` vẫn thuộc phần hàng bán không bị khiếu nại.

**Đối chiếu giá trị:**

| Chỉ tiêu | Phép tính | Kết quả |
| --- | --- | ---: |
| Giá trị hóa đơn trước thuế | 2 × 12.000.000 | 24.000.000 VND |
| Thuế giả định trên hóa đơn | 10% × 24.000.000 | 2.400.000 VND |
| Tổng hóa đơn | 24.000.000 + 2.400.000 | **26.400.000 VND** |
| Credit memo trước thuế | 1 × 12.000.000 | 12.000.000 VND |
| Thuế điều chỉnh giả định | 10% × 12.000.000 | 1.200.000 VND |
| Tổng credit memo | 12.000.000 + 1.200.000 | **13.200.000 VND** |
| Giá trị còn lại sau ghi có | 26.400.000 − 13.200.000 | **13.200.000 VND** |

Trong ví dụ, credit memo có thể tạo bút toán Nợ điều chỉnh doanh thu **12.000.000**, Nợ điều chỉnh thuế đầu ra **1.200.000**, Có phải thu khách hàng **13.200.000 VND**. Nếu hóa đơn gốc vẫn chưa thanh toán và không phát sinh khoản nào khác, số phải thu còn lại là **13.200.000 VND**. Nếu hóa đơn đã được thanh toán toàn bộ, kết quả là số dư có/đối trừ hoặc nghĩa vụ hoàn tiền cần giải quyết theo quy trình, không được kết luận khách còn nợ 13.200.000 VND chỉ từ phép trừ hóa đơn.

**Điều kiện đóng hợp lệ** đối với `CMP-0091`: serial lỗi đã được xác minh với giao hàng gốc, `RD-68011` đã nhận đúng một thiết bị, kết quả kiểm tra hợp lệ, `CM-90031` tham chiếu đúng nguồn và có bút toán FI-AR thành công, thông báo kết quả đã gửi cho khách. Trường hợp chính sách yêu cầu hoàn tiền, cần thêm bằng chứng clearing hoặc payment phù hợp.

## 6. Thiết kế dữ liệu truy vết và quy tắc đối chiếu

Trong triển khai thực tế, cần phân biệt **khóa nghiệp vụ** với chuỗi hiển thị. Một bản ghi truy vết hoặc báo cáo kiểm soát có thể giữ các trường sau:

| Nhóm | Trường nên có | Quy tắc kiểm tra |
| --- | --- | --- |
| Hồ sơ dịch vụ | Complaint ID, source system, trạng thái, loại vấn đề, ngày tiếp nhận | ID phải phân biệt theo hệ thống nguồn nếu dữ liệu nhiều hệ thống |
| Khách hàng | Sold-to BP, ship-to BP, payer BP, người yêu cầu | Kiểm tra quan hệ đối tác và bên được quyền nhận credit memo |
| Sản phẩm | Material ID, serial, equipment ID nếu có | Đối chiếu lịch sử giao hàng thực tế; không xác thực chỉ theo tên material |
| Bán hàng | Sales order ID/item, delivery ID/item, billing ID/item | Bảo toàn dòng tham chiếu; xử lý trường hợp giao/lập hóa đơn từng phần |
| Trả hàng | Return order ID/item, goods receipt ID/item, material + serial thực nhận | Số lượng nhận thực tế không vượt mức được chấp nhận ngoài chính sách |
| Tài chính | Credit memo request ID/item nếu có, credit memo billing ID/item, FI document | Không gộp trạng thái yêu cầu ghi có với trạng thái ghi sổ |
| Kết quả | Quyết định, người duyệt, ngày hiệu lực, số tiền/tiền tệ, tình trạng thanh toán | Truy vết được kết quả cuối cùng và các điều chỉnh/hủy |

Một khiếu nại có thể liên kết **nhiều** dòng chứng từ (ví dụ hai serial lỗi trên hai hóa đơn); ngược lại nhiều khiếu nại có thể nhắc tới **cùng** hóa đơn hoặc serial. Vì vậy thiết kế quan hệ thường cần bảng/liên kết nhiều-nhiều, kiểm tra trùng logic và lưu lịch sử thay đổi. Đừng đặt ràng buộc giả định `1 complaint = 1 invoice = 1 credit memo` nếu quy trình không đảm bảo điều đó.

Để xác định độ bao phủ tài chính, tính giá trị đã ghi có ròng từ **chứng từ ghi có thực tế sau khi loại/đảo phần bị hủy**, sau đó so sánh với hạn mức xử lý được duyệt. Nếu một credit memo được tạo độc lập với returns order, vẫn phải giữ tham chiếu tới khiếu nại và hóa đơn gốc theo cách mà hệ thống và quy trình tích hợp hỗ trợ (trường tham chiếu, quan hệ chứng từ hoặc mapping đối soát). Việc người dùng gõ mã vào một ô ghi chú chưa chắc tạo ra liên kết dữ liệu có thể đối chiếu tự động.

### Các dấu hiệu bất thường và hướng điều tra

| Dấu hiệu | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Khiếu nại ghi `BP-A`, hóa đơn lại thuộc `BP-B` | Nhầm sold-to/ship-to, khách đại lý hoặc chọn sai hồ sơ | Kiểm tra partner functions, hợp đồng, giao hàng và bên có quyền yêu cầu |
| Serial có trong hồ sơ nhưng không có trong delivery gốc | Nhập sai serial, hàng được thay trước đó, lịch sử serial chưa đồng bộ | Tra lịch sử serial/equipment, phiếu giao/thay thế và nguồn dữ liệu |
| Có returns order nhưng không thấy goods receipt | Hàng chưa về kho, thiếu thao tác hoặc tích hợp lỗi | Kiểm tra returns delivery, posting log, số lượng thực nhận |
| Đã nhận một serial nhưng credit memo cho hai đơn vị | Sao chép nhầm số lượng hoặc thiếu kiểm soát trả từng phần | So khớp serial, quantity ở từng item, số đã ghi có trước đó |
| Nhân viên báo “đã hoàn tiền” nhưng chỉ có credit memo request | Hiểu nhầm giai đoạn phê duyệt với chứng từ kế toán | Xác nhận billing, FI document, clearing/payment và ngân hàng nếu áp dụng |
| Credit memo tạo hai lần cho cùng lỗi | Tích hợp gửi lại, phê duyệt lặp, hồ sơ trùng | Truy khóa tham chiếu complaint + billing item + serial, kiểm tra chứng từ hủy |
| Credit memo đúng số lượng nhưng lệch tiền | Chiết khấu, điều kiện giá, thuế, tỷ giá hoặc phí | So pricing conditions và tax determination ở cấp dòng; đối chiếu FI |
| Đóng khiếu nại dù còn bước kiểm định hoặc giao hàng thay thế | Trạng thái liên phân hệ không đồng bộ | Đọc trạng thái từng chứng từ và nhật ký tích hợp, xác minh nghiệm thu |

## 7. Bộ tình huống kiểm thử chức năng

Khi cấu hình hoặc nghiệm thu quy trình, kiểm tra cả trường hợp thuận lợi lẫn trường hợp có sai lệch:

| Kịch bản | Dữ liệu đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| **T1 — Trả một serial hợp lệ** | Hóa đơn hai thiết bị; khiếu nại một serial được giao | Liên kết đúng delivery item, nhận trả một đơn vị và chỉ ghi có phần được duyệt |
| **T2 — Serial không thuộc giao hàng** | Material đúng, serial khác với các serial đã giao cho khách | Chặn hoặc chuyển xác minh thủ công; không tự ghi có theo tên khách |
| **T3 — Người khiếu nại là ship-to** | Ship-to khác sold-to/payer | Giữ được người phản ánh và xác định đúng bên được nhận chứng từ tài chính |
| **T4 — Trả một phần qua nhiều lần** | Một hóa đơn nhiều đơn vị, hai lượt nhận trả | Tổng lượng nhận/ghi có hợp lệ không vượt lượng đã bán theo chính sách |
| **T5 — Đề nghị ghi có chưa được duyệt** | Có request, chưa có credit memo billing | Trạng thái tài chính vẫn chờ; không báo công nợ đã giảm |
| **T6 — Credit memo đã phát hành nhưng lỗi FI** | Có chứng từ billing, accounting document thiếu hoặc lỗi | Phát hiện chênh lệch, chuyển xử lý; không kết thúc nghĩa vụ công nợ |
| **T7 — Ghi có không nhận lại hàng** | Giảm giá có lý do và phê duyệt | Không phát sinh chứng từ nhập kho giả; vẫn truy được hóa đơn và FI |
| **T8 — Hủy credit memo và lập lại** | Credit memo cũ được hủy, có chứng từ thay thế | Đối chiếu theo giá trị ròng, không đếm đôi |
| **T9 — Đã thanh toán hóa đơn gốc** | Hóa đơn đã cleared trước khi ghi có | Nhận diện số dư có, clearing/hoàn tiền và trạng thái nghĩa vụ thực tế |
| **T10 — Khiếu nại qua hệ thống dịch vụ khác** | Complaint ở Service Cloud, billing/returns ở S/4HANA | Mã ánh xạ xuyên hệ thống đầy đủ, lỗi đồng bộ được phát hiện và xử lý |

Trong biên bản UAT, nên ghi **bước thực hiện, dữ liệu đầu vào, số chứng từ thực tế, màn hình/báo cáo kiểm chứng, kết quả mong đợi và kết quả quan sát được**. Một ca chỉ được đánh dấu Pass khi trạng thái hồ sơ phù hợp với chứng từ kho và FI, không dựa riêng vào thông báo thành công trên màn hình dịch vụ.

## 8. Checklist chốt hồ sơ và điểm cần nhớ

- [ ] Khách hàng và các vai trò đối tác được xác thực; bên nhận quyền lợi tài chính được xác định.
- [ ] Material + serial/equipment khớp với lịch sử giao hàng hoặc có bằng chứng giải thích ngoại lệ.
- [ ] Số sales order, outbound delivery, invoice và **dòng** tương ứng đã được ghi nhận.
- [ ] Số lượng yêu cầu trả, đã nhận, được duyệt và đã ghi có được đối chiếu; không xử lý trùng.
- [ ] Nếu nhận hàng: có chứng từ goods receipt thực tế và kết quả xử lý chất lượng/tồn kho.
- [ ] Nếu ghi có: có credit memo billing hợp lệ và bút toán FI-AR đối ứng; thuế, tiền tệ, số tiền được kiểm tra.
- [ ] Nếu đã hứa hoàn tiền: trạng thái đối trừ/thanh toán được xác minh riêng.
- [ ] Hồ sơ khiếu nại giữ đường dẫn chứng từ, kết quả, phê duyệt, thông báo khách và lịch sử hủy/sửa.

**Nguyên tắc cốt lõi:** khiếu nại là điểm khởi đầu của xử lý dịch vụ; **serial và chứng từ giao hàng** chứng minh đơn vị hàng liên quan; **hóa đơn gốc** xác định căn cứ thương mại; **returns receipt** chứng minh hàng đã quay lại kho; **credit memo và FI-AR** chứng minh tác động tài chính. Chỉ khi các mắt xích áp dụng cho phương án xử lý được đối chiếu nhất quán, người thực hiện SAP Functional mới có đủ cơ sở xác nhận kết quả nghiệp vụ.
