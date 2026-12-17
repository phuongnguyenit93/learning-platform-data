# Kiểm chứng stock transport, intercompany sales hoặc giao dịch nội bộ theo kịch bản

> **Chương:** Tích hợp liên phân hệ  
> **Phạm vi:** SAP_FUNCTIONAL — cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch.

## 1. Mục tiêu và nguyên tắc

Sau bài này, người học có thể:

1. Nhận diện đúng ba nhóm nghiệp vụ: **điều chuyển tồn kho giữa nhà máy (stock transport)**, **bán hàng liên công ty (intercompany sales)** và **giao dịch nội bộ không phát sinh bán hàng cho khách ngoài**.
2. Xác định **company code**, plant, sales organization, purchasing organization, kho, đối tác nội bộ và pháp nhân chịu trách nhiệm trong từng kịch bản.
3. Truy vết giao dịch từ chứng từ yêu cầu/đơn hàng đến **outbound delivery, goods issue, goods receipt, billing, invoice receipt, tài liệu kế toán**, tùy luồng thực sự được cấu hình.
4. Đối chiếu lượng hàng và giá trị ở hai đầu, nhận diện sai lệch *stock in transit*, doanh thu/chi phí nội bộ, công nợ, thuế, tài khoản và đối tượng CO.
5. Lập bảng bằng chứng, xử lý giao dịch thiếu bước hoặc sai cấu hình mà không sửa tùy ý chứng từ đã hạch toán.

Một giao dịch liên phân hệ có thể **đúng ở MM nhưng chưa hoàn tất ở SD hoặc FI**. Ví dụ, nhà máy nguồn đã ghi xuất 100 chiếc nhưng nhà máy nhận mới ghi nhập 97 chiếc; hoặc công ty cấp hàng đã lập hóa đơn nội bộ nhưng công ty nhận chưa ghi nhận hóa đơn. Vì vậy, kiểm tra **đúng chứng từ, đúng mốc thời gian, đúng pháp nhân và đúng trạng thái hạch toán** quan trọng hơn việc chỉ thấy màn hình báo “đã xử lý”.

**Quy ước trong bài:** các mã plant, company code, số liệu và giá trong ví dụ đều là **giả định học tập**; không phải dữ liệu hoặc customizing của một hệ thống SAP thực tế. Tên movement type, loại chứng từ, billing type và giao diện thường gặp chỉ có giá trị tham khảo; doanh nghiệp phải kiểm tra cấu hình SAP ECC/SAP S/4HANA và các mở rộng đang sử dụng.

## 2. Phân biệt đúng kịch bản trước khi truy chứng từ

| Kịch bản | Pháp nhân | Đầu vào nghiệp vụ | Chứng từ/kết quả cần thấy | Điểm dễ nhầm |
|---|---|---|---|---|
| **STO trong cùng company code** (*intra-company stock transport*) | Hai plant có cùng company code | Nhu cầu chuyển hàng từ plant A sang B; có thể dùng stock transport order (STO) | STO, chứng từ xuất/nhập, delivery nếu dùng shipping, hàng đang chuyển nếu dùng hai bước | Có xuất hàng không có nghĩa bên nhận đã nhận; thông thường không cần hóa đơn bán hàng liên công ty. |
| **STO giữa hai company code** (*cross-company stock transport*) | Plant cấp hàng và plant nhận thuộc các company code khác nhau | Một bên mua hàng từ pháp nhân nội bộ khác, có quy trình giao vận | Purchasing document, delivery, GI, GR, luồng internal billing và invoice receipt nếu kịch bản có xuất hóa đơn | Luồng có thể phát sinh công nợ và thuế giữa các công ty; không thể kiểm như điều chuyển nội bộ cùng pháp nhân. |
| **Intercompany sales** | Sales organization bán cho khách ngoài thuộc công ty A; plant giao hàng thuộc công ty B | Sales order cho **khách bên ngoài**, giao trực tiếp từ plant công ty B | Sales order, delivery, GI, hóa đơn A gửi khách, hóa đơn nội bộ B gửi A, chứng từ FI | **Không đồng nghĩa cross-company STO**: kịch bản bán cho khách ngoài thường không cần STO để giao hàng trực tiếp. |
| **Chuyển kho nội bộ không có STO** | Có thể cùng plant hoặc khác plant, tùy phương án | Transfer posting hoặc chuyển storage location/plant | Material document, stock/batch/serial và có thể accounting document | Không mặc nhiên tồn tại outbound delivery, PO hoặc billing. |
| **Phân bổ hoặc quyết toán chi phí nội bộ** | Một hoặc nhiều đơn vị tổ chức theo cấu hình CO/FI | Dịch vụ nội bộ, phân bổ chi phí, activity allocation, settlement | Chứng từ CO và, nếu có tích hợp thích hợp, tài liệu FI; các đối tượng nhận/gửi | Không có xuất/nhập hàng; dùng kiểm soát cost element và đối tượng CO thay cho đối chiếu số lượng hàng. |

**Phân nhánh bắt buộc:** trước khi kiểm tra chi tiết, trả lời “*Hàng đi đến một plant nội bộ để nhập kho, hay từ plant khác công ty giao thẳng cho khách ngoài?*”. Đó là dấu hiệu quyết định nên lần theo **STO** hay **intercompany sales**. Việc hai công ty cùng thuộc một tập đoàn không làm chúng trở thành cùng company code trên SAP.

## 3. Dữ liệu chủ và điều kiện tích hợp

Đối với hàng hóa, cần khóa đồng thời các yếu tố:

- **Tổ chức:** company code cấp hàng/nhận, plant, storage location, purchasing organization, sales organization, distribution channel, shipping point và valuation area; xác nhận mỗi plant thuộc company code nào.
- **Vật tư:** material number, loại định giá, đơn vị cơ sở/đơn vị mua-bán, batch, serial nếu quản lý, tình trạng tồn có thể dùng và cách xác định giá trị tồn.
- **Đối tác:** mã customer/supplier hoặc Business Partner đại diện cho pháp nhân nội bộ theo mô hình dữ liệu đang triển khai; partner function, dữ liệu thanh toán, tài khoản đối chiếu, dữ liệu thuế và thông tin giao dịch liên công ty.
- **Logistics:** shipping data, tuyến vận chuyển, ngày giao dự kiến, availability check, loại delivery, item category, movement type được gán; cách quản lý tồn trên đường.
- **Pricing và kế toán:** giá chuyển nội bộ/giá mua, điều kiện thuế, tiền tệ/tỷ giá, tài khoản doanh thu, tồn kho, COGS, GR/IR, công nợ phải thu/phải trả, profit center hoặc đối tượng CO.
- **Điều khiển quy trình:** document type, item category, schedule line, copy control, billing relevance, output/interface, trạng thái giao dịch và quyền hạch toán; kiểm tra có cơ chế tự động tạo hoặc đối chiếu hóa đơn không.

Một lỗi “thiếu công nợ” có thể do **luồng không yêu cầu intercompany billing**, chưa lập billing, chưa chuyển FI hoặc bị chặn tài khoản/thuế; không thể kết luận chỉ từ việc đã có goods issue. Ngược lại, một billing đã tạo nhưng chưa hạch toán cũng chưa tương đương tài liệu kế toán hoàn chỉnh.

### 3.1. Bảng khóa truy vết

Khi lập biên bản đối chiếu, ghi ít nhất:

| Đầu mối | Khóa hoặc dữ liệu cần lưu | Cần kiểm chứng |
|---|---|---|
| Yêu cầu hoặc đơn hàng | STO/PO number + item, hoặc external sales order + item | Bên đặt, bên cấp, vật tư, lượng, tiền tệ, plant, ngày dự kiến |
| Giao hàng | Outbound delivery + item, quantity, batch, PGI timestamp | Có giao từ đúng company code và plant? Có ghi xuất hay mới chỉ tạo delivery? |
| Hạch toán kho | Material document + year + item, movement, posting date | Lượng xuất/nhập thực tế, stock type, stock in transit, vật tư/plant |
| Nhận hàng | Goods receipt + item, quantity, chứng từ tham chiếu | Bên nhận đã ghi nhập bao nhiêu và vào stock type nào? |
| Billing | Customer invoice, intercompany invoice, cancel/credit memo nếu có | Hóa đơn thuộc pháp nhân nào, cho đối tác nào, số lượng và giá trị nào? |
| Kế toán | Accounting document + company code + fiscal year | Debit/credit, G/L, AR/AP, GR/IR, thuế, tiền tệ, chênh lệch giá |
| CO/quản trị | Profit center, cost center, internal order, segment | Chi phí và doanh thu được ghi cho đúng đối tượng, kỳ và bên chịu trách nhiệm? |

**Nguyên tắc:** chứng từ phải được liên kết bằng **document flow/reference thực tế**. Trùng mã vật tư, trùng ngày hoặc trùng lượng không đủ chứng minh hai chứng từ thuộc cùng giao dịch.

## 4. Phương pháp kiểm chứng từ đầu đến cuối

Một phương pháp áp dụng chung cho từng kịch bản:

1. **Chốt ranh giới pháp nhân và thời gian.** Ghi hai company code, plant, định giá, loại hàng, ngày giao/nhận, kỳ FI và múi giờ nếu hệ thống tích hợp. Phân biệt transaction date, posting date và document date.
2. **Nhận diện luồng chuẩn đã chọn.** Có STO không? Có shipping/delivery không? Giao cho plant nhận hay khách cuối? Luồng có một bước hay hai bước, có billing/IR không? Vẽ các bước thực tế theo cấu hình đã duyệt.
3. **Chốt số liệu nguồn.** Dùng đơn vị tính và quy đổi đã xác minh. Ghi số lượng đặt, giao, xuất, nhận, trả lại, hủy, đang đi đường và số lượng mở; tính theo từng item/batch nếu cần.
4. **Đi theo document flow.** Bắt đầu từ PO/STO hoặc sales order; xác định chứng từ downstream và tình trạng từng bước. Lưu số chứng từ để đối chiếu giữa MM, SD, FI và CO.
5. **Đối chiếu tồn kho.** So sánh lượng nguồn đã xuất, lượng đang vận chuyển, đã nhận, bị trả và sai khác; kiểm tra stock type, batch/serial và kỳ hạch toán.
6. **Đối chiếu giá trị.** Kiểm tra giá trị xuất kho, định giá khi nhận, giá nội bộ, giá bán bên ngoài, các khoản thuế/chi phí vận chuyển, tiền tệ/tỷ giá, công nợ, GR/IR, doanh thu và giá vốn.
7. **Đánh giá trạng thái ngoại lệ.** Thiếu hàng, giao một phần, chưa PGI, GR bị chặn, billing block, sai partner/pricing, thiếu invoice receipt, chứng từ FI chưa hạch toán hoặc hạch toán sai kỳ.
8. **Sửa theo chứng từ có thẩm quyền và kiểm thử lại.** Dùng quy trình reverse, return, credit/debit memo, bổ sung/cải chính chứng từ hoặc điều chỉnh master/configuration theo quyền; không chỉnh tay số dư để che giao dịch thiếu bước.

~~~mermaid
flowchart TD
    A[Nhận kịch bản và chứng từ gốc] --> B{Có khách hàng bên ngoài?}
    B -- Có --> C[Kiểm tra external sales order và công ty giao hàng]
    C --> D[Kiểm tra delivery, PGI, hóa đơn khách và intercompany billing]
    B -- Không --> E{Hai plant khác company code?}
    E -- Không --> F[Kiểm tra intra-company STO hoặc transfer posting]
    E -- Có --> G[Kiểm tra cross-company STO, hóa đơn và công nợ]
    D --> H[Đối chiếu lượng, giá trị, FI CO và trạng thái]
    F --> H
    G --> H
    H --> I{Cân đối và đúng quy trình?}
    I -- Không --> J[Truy chứng từ thiếu, sai dữ liệu hoặc sai cấu hình]
    J --> H
    I -- Có --> K[Lưu bằng chứng và xác nhận]
~~~

## 5. Kịch bản A — Stock transport giữa hai plant cùng company code

### 5.1. Đề bài

Tập đoàn có company code **C100** và hai plant:

- **PL-A**: plant cung cấp; **PL-B**: plant nhận, cả hai cùng company code C100.
- Chuyển **100 chiếc** vật tư **FG-101** từ PL-A sang PL-B theo **STO hai bước có delivery**.
- Trong bài giả định có giá trị chuẩn **80.000 VND/chiếc ở cả hai plant**, không có chênh lệch giá, chi phí vận chuyển vốn hóa, điều chỉnh tỷ giá hoặc khoản định giá khác.
- STO đặt 100 chiếc; outbound delivery 100 chiếc; **PGI 100 chiếc**. Bên nhận chỉ ghi **GR 97 chiếc** vì ba chiếc đang được kiểm tra chênh lệch vận chuyển; chưa có chứng từ trả lại hay xử lý mất hàng.

Trong nhiều cấu hình SAP chuẩn, intra-company STO có shipping dùng goods issue movement **641** và goods receipt **101**. Với STO hai bước không dùng delivery có thể gặp **351** khi xuất và **101** khi nhận. Các mã chỉ minh họa đường đi thường gặp; phải kiểm tra movement type thực tế đã post.

### 5.2. Sổ đối chiếu số lượng

| Chỉ tiêu | Số lượng (chiếc) | Ý nghĩa |
|---|---:|---|
| STO đặt | 100 | Số lượng theo yêu cầu, chưa phải lượng thực chuyển |
| Đã PGI từ PL-A | 100 | Lượng thực xuất từ nguồn |
| Đã GR vào PL-B | 97 | Lượng bên nhận thực nhận/hạch toán |
| **Chưa đối chiếu xong trên đường** | **3** | Phần chênh cần truy vết |
| Giá trị 100 chiếc theo giả định | 8.000.000 VND | 100 × 80.000 |
| Giá trị 97 chiếc đã GR theo giả định | 7.760.000 VND | 97 × 80.000 |
| Giá trị 3 chiếc còn chênh theo giả định | 240.000 VND | 3 × 80.000 |

Công thức hòa giải **theo giả định chưa có return, reversal và điều chỉnh**:

~~~text
Lượng đã PGI  = Lượng đã GR + Lượng còn trên đường/chưa xử lý
100 chiếc     = 97 chiếc    + 3 chiếc

Giá trị theo cùng đơn giá giả định:
8.000.000 VND = 7.760.000 VND + 240.000 VND
~~~

**Kết luận nghiệp vụ:** ba chiếc chưa được chứng minh là tổn thất chỉ vì chưa có GR. Có thể do hàng chưa đến, giao một phần, đếm thiếu, nhầm batch, chứng từ GR chưa ghi, số lượng đang được xử lý ở chứng từ khác hoặc sai ngày/kỳ. Trước khi ra quyết định xử lý mất hàng, cần đối chiếu vận đơn, phiếu xuất, phiếu nhận, thời điểm PGI/GR, batch, serial, stock in transit và các chứng từ đảo/điều chỉnh.

Với **hai bước**, tồn nguồn giảm khi PGI, tồn trên đường được phản ánh theo logic của luồng, và tồn tại plant nhận tăng khi GR; vì vậy **không lấy tồn kho tại plant nguồn + tồn có thể sử dụng tại plant nhận** rồi kết luận thiếu ba chiếc nếu chưa xét tồn trên đường. Việc có hay không có từng bút toán FI, tài khoản trung gian hoặc chênh lệch định giá phụ thuộc valuation area, giá và cấu hình; không kết luận “intra-company nên không có bút toán” trong mọi trường hợp.

### 5.3. Kiểm chứng thao tác

1. Từ STO kiểm tra plant cung cấp, plant nhận, material, item quantity và đơn vị tính.
2. Từ document flow tìm outbound delivery và kiểm tra lượng delivery, lượng **thực PGI**, posting date và stock type trước xuất.
3. Từ material document của GI đối chiếu movement, plant, valuation và các bút toán phát sinh (nếu có).
4. Từ history của STO và GR kiểm tra 97 chiếc đã vào đúng plant/kho/batch; xem có 3 chiếc ở stock in transit, GR blocked hoặc chứng từ khác không.
5. Đối chiếu chứng từ vận chuyển với thủ kho, xác định ngoại lệ và chủ sở hữu xử lý.
6. Khi thiếu hàng thực sự, dùng quy trình tổn thất/claim/điều chỉnh đã phê duyệt; không sửa số lượng STO hoặc tạo GR khống.

## 6. Kịch bản B — Cross-company STO giữa hai pháp nhân

### 6.1. Đề bài

Hai plant khác company code:

| Dữ kiện | Giá trị |
|---|---|
| Bên cấp | Company code **C200**, plant **PL-S** |
| Bên nhận | Company code **C300**, plant **PL-R** |
| Material | **FG-202** |
| Lượng đặt và giao | **40 chiếc**, không thiếu hàng trong kịch bản cơ sở |
| Giá vốn sổ sách của bên cấp | **70.000 VND/chiếc** |
| Giá chuyển nội bộ theo thỏa thuận/PO | **95.000 VND/chiếc** |
| Thuế, vận chuyển, tỷ giá | Bỏ qua trong ví dụ số học; phải kiểm tra trong nghiệp vụ thật |
| Hàng tồn bên nhận cuối kỳ | Giả sử **40 chiếc vẫn còn tồn** để minh họa chênh lệch lợi nhuận nội bộ khi hợp nhất |

Cross-company STO có shipping theo cấu hình hai bước thường có **GI movement 643** và **GR movement 101**; các chứng từ có thể đi qua purchasing, outbound delivery, billing và invoice receipt, tùy thiết kế. Đây là hai pháp nhân nên giá mua của bên nhận, giá bán nội bộ của bên cấp, thuế và công nợ phải được kiểm riêng.

### 6.2. Chuỗi cần kiểm tra

| Bước | Vai trò bên cấp C200 | Vai trò bên nhận C300 |
|---|---|---|
| Tạo nhu cầu | Xác nhận nguồn và khả năng giao | Tạo/duyệt purchasing document/STO với giá, material, plant và đối tác nội bộ |
| Giao vận | Tạo outbound delivery, picking, **PGI 40 chiếc** | Theo dõi hàng đang chuyển; chưa tự coi là tồn khả dụng |
| Nhận | Cung cấp chứng từ tham chiếu giao hàng | **GR 40 chiếc** đúng material/plant/stock type |
| Giao dịch giá trị | Lập **intercompany billing** nếu luồng yêu cầu | Tiếp nhận, đối chiếu và hạch toán **invoice receipt/AP** nếu luồng yêu cầu |
| Đối chiếu FI | Kiểm tra giá vốn, doanh thu/phải thu nội bộ, thuế | Kiểm tra hàng tồn, GR/IR, phải trả nội bộ, thuế và chênh lệch giá |

Đặc biệt, **GR đã ghi** không chứng minh hóa đơn nhà cung cấp nội bộ đã được tiếp nhận, và **intercompany billing đã tạo** không chứng minh bên nhận đã hạch toán invoice receipt.

### 6.3. Tính số lượng và giá trị minh họa

~~~text
Bên cấp:
  Hàng xuất theo giá vốn        = 40 × 70.000 = 2.800.000 VND
  Giá trị bán nội bộ giả định   = 40 × 95.000 = 3.800.000 VND
  Chênh lệch trước thuế/chi phí = 1.000.000 VND

Bên nhận:
  Giá mua nội bộ theo PO        = 40 × 95.000 = 3.800.000 VND
  GR và hóa đơn nội bộ kỳ vọng  = 3.800.000 VND trước thuế,
    nếu hệ thống định giá và cấu hình đúng giả định của bài.
~~~

Việc ghi Nợ/Có cụ thể ở thời điểm GI, GR và invoice phụ thuộc định giá, thời điểm chuyển quyền sở hữu, tài khoản tự động, giá, thuế và kiểu luồng được cấu hình. Khi kiểm thực tế, **không suy ra số bút toán chỉ từ bảng tính**; phải mở tài liệu FI và hạch toán định giá của từng công ty.

Trong phạm vi **hợp nhất báo cáo** (nếu hai công ty cùng tập đoàn và 40 chiếc còn trong kho bên nhận), chênh lệch **1.000.000 VND** có thể là **lợi nhuận nội bộ chưa thực hiện** cần xử lý theo chính sách và hệ thống hợp nhất. Giao dịch liên công ty trong SAP vận hành không tự bảo đảm đã thực hiện các bút toán loại trừ hợp nhất.

### 6.4. Ngoại lệ cần phân biệt

- **PGI 40, GR 38:** hai chiếc còn cần truy; kiểm stock in transit, chứng từ GI/GR, vận đơn, return và kỳ hạch toán.
- **GR 40 nhưng invoice receipt chưa có:** tồn có thể đã được hạch toán, nhưng GR/IR và phải trả chưa hoàn tất; cần đối chiếu điều kiện hóa đơn và chứng từ billing nội bộ.
- **Billing 40 nhưng GR 38:** có thể cần credit/debit, giao nhận còn lại hoặc xử lý khiếu nại; không điều chỉnh giá trị bằng tay cho “khớp”.
- **Giá PO 95.000 khác giá billing 97.000:** phân tích điều kiện pricing, tiền tệ, ngày giá, quantity, thuế, chênh lệch giá/GR/IR; không cho rằng mọi chênh lệch là lỗi số học.
- **Hàng đã nhận nhưng tồn chưa khả dụng:** xem stock type, kiểm định QM, batch/serial và điều kiện release, không chỉ nhìn vào GR.

## 7. Kịch bản C — Intercompany sales cho khách hàng bên ngoài

### 7.1. Nhận diện đúng cấu trúc

Giả sử:

- **C400** là company code của sales organization tiếp nhận đơn hàng từ khách hàng ngoài **CUSTOMER-X**.
- **C500** sở hữu plant **PL-D**, trực tiếp xuất hàng đến **CUSTOMER-X** theo sales order của C400.
- Số lượng giao **10 chiếc**, giá bán khách ngoài **120.000 VND/chiếc**.
- Giá thanh toán nội bộ giữa C500 và C400 **85.000 VND/chiếc**.
- Giá vốn hàng xuất theo sổ của C500 **70.000 VND/chiếc**.
- Bỏ qua thuế, vận chuyển, chiết khấu, tỷ giá và các chênh lệch chi phí khác để tập trung vào document flow.

Sơ đồ tổ chức:

~~~mermaid
flowchart LR
    CU[Khách hàng ngoài CUSTOMER-X]
    S[C400: công ty bán hàng]
    D[C500: plant PL-D cấp hàng]
    CU -->|Sales order đặt với C400| S
    D -->|Giao hàng vật lý trực tiếp| CU
    S -->|Hóa đơn thương mại 1.200.000 VND| CU
    D -->|Intercompany billing 850.000 VND| S
~~~

Đây là **intercompany sales**, không phải mặc nhiên một **cross-company STO**. Không tạo STO chỉ để mô phỏng đường đi giao hàng nếu khách hàng ngoài nhận trực tiếp từ plant khác company code. Trong môi trường thực, cần kiểm tra customer master/BP cho bên bán nội bộ, intercompany pricing, phân quyền billing và integration với FI.

### 7.2. Document flow cần thấy

1. **External sales order** do sales organization thuộc C400 tạo cho CUSTOMER-X; sales order item xác định delivering plant PL-D thuộc C500.
2. **Outbound delivery** được tạo và xử lý tại plant PL-D; picking/packing, batch/serial và **post goods issue (PGI)** dựa trên hàng thực giao.
3. **Customer billing** do công ty bán hàng C400 lập cho CUSTOMER-X, theo lượng/giá thực được phép lập hóa đơn.
4. **Intercompany billing** do công ty giao hàng C500 lập cho C400 theo các điều kiện pricing nội bộ và billing relevance đã cấu hình.
5. **FI/CO:** kiểm tra tài liệu phát sinh ở C400 (doanh thu khách, phải thu khách, chi phí/phải trả nội bộ hoặc xử lý tương đương) và ở C500 (xuất tồn, giá vốn, doanh thu/phải thu nội bộ), theo các bước kế toán thực tế của hệ thống.

Các hóa đơn có thể lập theo lịch billing và điều kiện riêng; **thứ tự chính xác, loại hóa đơn và việc tạo tự động không được giả định cố định**. Kiểm tra document flow cùng trạng thái hạch toán FI cho từng hóa đơn.

### 7.3. Đối chiếu giá trị và lợi nhuận ở mức nghiệp vụ

| Thành phần | Công thức | Số tiền trước thuế |
|---|---|---:|
| Bán cho khách ngoài tại C400 | 10 × 120.000 VND | **1.200.000 VND** |
| Billing nội bộ C500 → C400 | 10 × 85.000 VND | **850.000 VND** |
| Giá vốn tại C500 | 10 × 70.000 VND | **700.000 VND** |
| Biên lợi nhuận phân tích tại C400 | 1.200.000 − 850.000 | **350.000 VND** |
| Biên lợi nhuận phân tích tại C500 | 850.000 − 700.000 | **150.000 VND** |
| **Lợi nhuận gộp toàn nhóm trước điều chỉnh/thuế** | 1.200.000 − 700.000 | **500.000 VND** |

Ở đây **350.000 và 150.000 VND là phép phân tích kinh tế theo các giả định**, không phải tuyên bố mọi hệ thống đều ghi đúng một tài khoản doanh thu/COGS ở mỗi bước. Phải xem account determination và thời điểm FI/CO posting để kết luận trên chứng từ thật. Khi hợp nhất, khoản **doanh thu/chi phí nội bộ 850.000 VND** cần được xử lý loại trừ theo quy tắc hợp nhất, tránh báo cáo doanh thu cả nhóm bằng 2.050.000 VND. Chính sách kế toán, thuế liên công ty, transfer pricing và tài liệu pháp lý phải được kiểm theo pháp nhân và quốc gia.

### 7.4. Tình huống thiếu một hóa đơn

Nếu đã có **PGI 10**, **customer invoice 1.200.000** ở C400 nhưng **chưa có intercompany billing 850.000** ở C500, có thể doanh thu khách đã được ghi nhận trong khi đối chiếu nội bộ chưa hoàn tất. Hãy kiểm:

- Loại/billing relevance của delivery, intercompany customer, pricing và công ty sở hữu delivering plant.
- Billing due list, billing block, lỗi tạo/chuyển hóa đơn và trạng thái invoice; tránh tạo hóa đơn trùng nếu một chứng từ đã tồn tại nhưng chưa vào FI.
- Nếu hóa đơn đã post, đối chiếu FI document, AR/AP giữa C500 và C400, tiền tệ, kỳ hạch toán, thuế, chênh lệch giá và credit memo/reversal.
- Nếu customer billing chỉ cho 8/10 chiếc, không dùng giá trị 10 chiếc làm cơ sở đối chiếu; xác định đúng quantity được billing trong từng luồng.

## 8. Giao dịch nội bộ không đi qua STO hoặc bán hàng liên công ty

Không phải dịch chuyển hàng nào cũng cần PO, giao hàng và hóa đơn:

**Ví dụ 1 — Chuyển storage location trong cùng plant.** Công ty C100 chuyển 25 chiếc FG-101 từ kho SL-A sang SL-B. Nếu dùng transfer posting nội bộ phù hợp, chứng từ chính là **material document**, cập nhật số lượng tại hai storage location. Trong SAP thường gặp movement **311** cho chuyển kho giữa storage location trong cùng plant (trường hợp tồn không bị ràng buộc khác). Kiểm lượng hai đầu/batch/stock type và chứng từ kho; không tự mong đợi doanh thu bán hàng hay AR/AP.

**Ví dụ 2 — Chuyển plant không dùng STO.** Tùy quy trình và pháp nhân, có thể dùng transfer posting với movement phù hợp như **301** cho một bước giữa plant trong trường hợp cho phép. Đây không phải cùng luồng với STO hai bước có delivery: tại thời điểm hạch toán một bước, cách ghi giảm/tăng tồn và khả năng truy stock in transit khác nhau. Phải kiểm accounting impact theo valuation của các plant.

**Ví dụ 3 — Phân bổ chi phí nội bộ.** Cost center vận hành hỗ trợ cost center sản xuất. Việc xác định sender/receiver, cost element, lượng hoạt động hoặc allocation base, kỳ và tài liệu CO là trọng tâm; không áp dụng công thức PGI = GR cho nghiệp vụ hoàn toàn không có vật tư. Nếu giao dịch đi qua hai company code, cần kiểm các tài liệu liên công ty và cơ chế ghi nhận FI phù hợp thay vì giả định một posting CO đơn thuần đã cân đối pháp nhân.

## 9. Đối chiếu sổ liệu giữa MM, SD, FI và CO

### 9.1. Đối chiếu số lượng theo document flow

Với một STO **hai bước** và chưa phát sinh hủy/return:

\[
Q_{\text{đã PGI}}=Q_{\text{đã GR}}+Q_{\text{còn trên đường/chưa xử lý}}
\]

Để kiểm tổng quát, bổ sung các movement đảo, chuyển hoàn, hàng trả và điều chỉnh theo dấu. Không dùng công thức đơn giản trên nếu có **một bước**, GR cho nhiều lần delivery, split item, thay đổi đơn vị tính, partial return hoặc nghiệp vụ không dùng stock in transit.

Trong intercompany sales, phải đối chiếu **giao cho khách thực tế ↔ số lượng external billing ↔ số lượng intercompany billing** trên **cùng item và quy tắc billing**, đồng thời xem ghi nhận return và credit/debit memo. Hai luồng billing không phải lúc nào có lịch lập hóa đơn giống nhau nhưng chênh lệch cần được giải thích.

### 9.2. Đối chiếu giá trị và tài khoản

| Hạng mục | Câu hỏi kiểm chứng | Nguyên nhân thường gây lệch |
|---|---|---|
| **Định giá tồn** | Giá ghi xuất nguồn và giá ghi nhập đích dựa trên price control/valuation area nào? | Standard/moving average price, material ledger, price difference, chênh lệch currency |
| **Giá nội bộ** | PO, intercompany billing và invoice receipt cùng pricing/date/currency chưa? | Pricing procedure, điều kiện giá, thay đổi giá, chiết khấu, unit conversion |
| **Stock in transit/GR/IR** | Có lượng/giá trị chưa nhận hoặc đã nhận chưa có hóa đơn không? | Posting chưa chạy, bị chặn, thiếu invoice receipt, cut-off khác kỳ |
| **AR/AP nội bộ** | Cùng đối tác, số tiền, loại tiền, kỳ và chứng từ reversal chưa? | Sai BP/customer/supplier, partner function, thuế, tỷ giá, hạch toán một phía |
| **Doanh thu & COGS** | Doanh thu khách ngoài, nội bộ và giá vốn xuất tại đúng company code chưa? | Account determination, sai plant/company code, PGI chưa post, billing chưa chuyển FI |
| **Thuế, pháp lý** | Giao dịch có nghĩa vụ thuế, hóa đơn và hồ sơ chuyển giá gì? | Quốc gia khác, thuế suất, thời điểm phát hành, quy định công ty |
| **CO/profit center** | Đúng người chịu chi phí/doanh thu và kỳ ghi nhận chưa? | Mapping profit center, cost center, settlement, internal order, document split |
| **Hợp nhất** | Giao dịch nội bộ đã được đối chiếu và loại trừ phù hợp chưa? | Đã hạch toán ở công ty riêng nhưng chưa đối chiếu intercompany hoặc chưa elimination |

Không áp một bộ tài khoản Nợ/Có cố định cho tất cả ba luồng. Trong SAP, tài liệu FI được sinh bởi từng nghiệp vụ theo **account determination và valuation đã cấu hình**. Chuyên viên SAP Functional phải mở chứng từ thật tại đúng company code, so sánh line item và chỉ kết luận sau khi đối chiếu cả chứng từ MM/SD nguồn.

### 9.3. Lọc thời điểm và trạng thái

Một báo cáo nhìn vào ngày 31/12 có thể ghi **PGI ngày 31/12** và **GR ngày 02/01**; cùng giao dịch nhưng tồn đường và kỳ FI khác nhau. Không tự cộng gộp số phát sinh của hai kỳ cho cân số dư ngày 31/12. Khi xác định chênh lệch, giữ:

- Cùng **key date/cut-off** và kỳ kế toán; phân biệt posting date và ngày tạo chứng từ.
- Cùng **material, plant, valuation, đơn vị tính, currency** và số chứng từ tham chiếu.
- Phân biệt **open**, **posted**, **reversed**, **partially processed** hoặc **blocked**.
- Xử lý **chênh lệch số lượng** tách biệt với **chênh lệch giá/thuế/tỷ giá**.

## 10. Hướng dẫn thao tác kiểm chứng trên SAP

Ứng dụng và t-code dưới đây là **đường tra cứu phổ biến**, phụ thuộc quyền và triển khai; trên S/4HANA có thể dùng ứng dụng Fiori tương ứng. Không tạo hoặc hạch toán chứng từ thật khi đang làm bài mô phỏng.

| Mục đích | Điểm kiểm tra thường gặp trong SAP GUI / Fiori | Cần lưu kết quả gì? |
|---|---|---|
| Xem STO/PO | **ME23N** hoặc ứng dụng hiển thị purchasing document | Company/plant, item, quantity, giá, delivery schedule, PO history |
| Kiểm delivery | **VL03N** hoặc Manage Outbound Deliveries | Ship-to, supplying plant, delivery quantity, batch, PGI status/date |
| Xem hàng hóa xuất/nhập | **MIGO** để xem material document hoặc các app material documents | Movement, lượng thực post, plant/storage, reference, reversal |
| Theo dõi stock in transit | Báo cáo **MB5T** nếu có/được dùng, hoặc app tương đương | Open transit theo STO/item và thời điểm; diễn giải phạm vi báo cáo |
| Xem sales order | **VA03** hoặc Manage Sales Orders | Selling sales organization, delivering plant, schedule, document flow |
| Xem billing | **VF03** hoặc ứng dụng billing tương ứng | Bill-to, loại hóa đơn, amount, currency, accounting status/reference |
| Xem FI | **FB03** hoặc app Journal Entries/Line Items phù hợp | Company code, fiscal year, document, AR/AP, G/L, tax, clearing |
| Kiểm tồn | **MMBE** hoặc stock overview/report tùy hệ thống | Stock type, unrestricted/quality/blocked, in-transit, batch |

Khi cần đối chiếu **invoice receipt của cross-company STO**, mở chứng từ logistics invoice và liên kết với PO/GR và FI theo công cụ được doanh nghiệp triển khai (ví dụ hiển thị logistics invoice trong MM). Không nhầm **billing document phát hành bởi bên cấp** với **invoice receipt hạch toán bởi bên nhận**.

## 11. Ma trận kiểm thử tối thiểu

| Test | Đầu vào/tình huống | Kết quả kỳ vọng cần xác nhận |
|---|---|---|
| **T01 — Intra-company STO đủ hàng** | STO 100, PGI 100, GR 100, cùng company code | Hai đầu lượng khớp, không còn open transit của item, đúng stock type; không tự sinh hóa đơn bán liên công ty nếu thiết kế không có. |
| **T02 — Intra-company STO nhận thiếu** | STO 100, PGI 100, GR 97 | Open transit/chênh 3 chiếc được nhận diện và có chứng từ truy vết; không tự mất/ghi nhận GR khống. |
| **T03 — Cut-off qua kỳ** | PGI cuối kỳ N, GR đầu kỳ N+1 | Báo cáo tại cuối N thể hiện lượng đang chuyển theo quy trình, reconciliation dùng cùng key date. |
| **T04 — Cross-company STO hoàn chỉnh** | C200 → C300, 40 chiếc; GI/GR/billing/IR đầy đủ | Đủ material/billing/accounting documents từng company; lượng 40; trước thuế price 95.000/chiếc nhất quán theo giả định. |
| **T05 — Cross-company thiếu IR** | Có GR và billing nội bộ nhưng chưa invoice receipt | Phát hiện khoản đối chiếu GR/IR hoặc AP chưa hoàn tất; trạng thái xử lý và người phụ trách rõ. |
| **T06 — Intercompany sales đủ chứng từ** | C400 bán khách; C500 cấp 10 chiếc | Có external billing ở C400 và internal billing C500 → C400, PGI cùng delivery và đối chiếu FI. |
| **T07 — Intercompany sales thiếu billing nội bộ** | PGI và external billing đã post, internal billing chưa có | Nhận diện đúng nghiệp vụ thiếu bước; kiểm billing due/block và FI, không tạo chứng từ trùng. |
| **T08 — Chênh giá/tiền tệ** | PO giá 95.000, billing 97.000 hoặc tỷ giá khác | Chênh lệch được giải thích bằng pricing, tax, rate, date hoặc account determination trước khi điều chỉnh. |
| **T09 — Return/reversal** | Có một phần hàng trả hoặc đảo PGI/GR | Dòng chứng từ và số lượng net sau return/reversal được đối chiếu; không cộng trùng chứng từ đảo. |
| **T10 — Nội bộ không có STO** | Chuyển storage location 25 chiếc trong plant | Có material movement/stock đúng, không đòi chứng từ AR/AP/billing không thuộc luồng. |

### 11.1. Tiêu chí để kết luận một test đạt

Một test chỉ được coi là đạt khi **đầu vào + chứng từ phát sinh + kết quả kho + hạch toán theo luồng** đều đúng với cấu hình và giả định được phê duyệt. Đặc biệt:

1. Không có lượng “không rõ ở đâu”: PGI, GR, transit, return/reversal phải hòa giải theo item và ngày.
2. Không có giá trị nội bộ vô chủ: phải nhận diện bên bán/bên mua, FI document, GR/IR, AR/AP và khoản chênh lệch cần xử lý.
3. Không dùng billing external thay cho billing internal và không coi tạo invoice là đã FI-post nếu trạng thái còn chặn.
4. Hạch toán ở các company code riêng phải phù hợp pháp nhân và được đối chiếu cho nhu cầu hợp nhất; không khẳng định tự động loại trừ.
5. Các ngoại lệ còn mở phải có mã chứng từ, nguyên nhân đã xác định hoặc giả thuyết cần kiểm tra, người xử lý và thời hạn nghiệp vụ.

## 12. Mẫu biên bản đối chiếu liên phân hệ

~~~text
SCENARIO:       STO_INTRA / STO_CROSS_COMPANY / INTERCOMPANY_SALES / INTERNAL
Nguồn:          Company code / plant / storage location
Đích:           Company code / plant / customer / storage location
Mã tham chiếu:  STO/PO hoặc SO + item
Vật tư, UoM:    Material / đơn vị cơ sở / batch nếu có
Cut-off:        Ngày, giờ / kỳ FI / currency

Chứng từ:
  Source order        : ...
  Delivery            : ... (nếu có)
  Material GI         : ... movement ... quantity ... date ...
  Material GR         : ... movement ... quantity ... date ...
  External billing    : ... (nếu có)
  Intercompany billing: ... (nếu có)
  Invoice receipt     : ... (nếu có)
  FI documents        : ... company code / fiscal year ...

Reconciliation:
  Ordered             : ... chiếc
  PGI net             : ... chiếc
  GR net              : ... chiếc
  Transit/unresolved  : ... chiếc
  Internal price      : ... / UoM / currency
  Internal billing    : ... (trước thuế)
  AP/AR, GR/IR         : ... tài khoản / giá trị / trạng thái
  External sales      : ... (nếu có)
  Inventory/CO impact : ...

Kết luận:
  Mức độ: PASS / EXCEPTION
  Nguyên nhân sai lệch hoặc điều kiện còn thiếu: ...
  Chứng cứ tham chiếu: ...
  Owner và phương án xử lý có phê duyệt: ...
~~~

Mẫu này giúp người kiểm chứng phân biệt **khoản đang vận chuyển hợp lệ**, **chứng từ chưa hoàn tất** và **lỗi cấu hình/dữ liệu chủ**, tránh ép số lượng hai đầu phải bằng nhau ngay tại thời điểm giao hàng đang trên đường.

## 13. Tự đối chiếu

**Câu 1.** STO cùng company code có PGI 100 chiếc, GR 97 chiếc, chưa có reverse hoặc return. Có thể kết luận ngay 3 chiếc đã mất không?

**Câu 2.** Hai plant thuộc company code khác nhau, có GR 40 chiếc và billing 3.800.000 VND từ bên cấp, nhưng bên nhận chưa có invoice receipt. Nghiệp vụ đã đối chiếu công nợ hoàn chỉnh chưa?

**Câu 3.** C400 bán cho khách ngoài 10 chiếc với giá 120.000 VND/chiếc; C500 trực tiếp giao hàng, giá nội bộ 85.000 VND/chiếc. Ai xuất hóa đơn cho khách và ai phát hành intercompany billing theo kịch bản?

**Câu 4.** Công ty có intercompany sales với external billing 1.200.000 VND và internal billing 850.000 VND. Có được cộng thành **doanh thu ngoài tập đoàn 2.050.000 VND** không?

**Câu 5.** Chuyển 25 chiếc giữa hai storage location của cùng plant bằng transfer posting có cần tìm hóa đơn intercompany và tài khoản AR/AP không?

**Gợi ý tự kiểm tra:**

1. **Không.** Ba chiếc là lượng đang chuyển/chưa xử lý theo đối chiếu ban đầu. Cần kiểm chứng từ logistics, stock in transit và nguyên nhân thực tế trước khi xác nhận mất hàng.
2. **Chưa.** Phải đối chiếu logistics invoice/invoice receipt, FI/GR/IR hoặc công nợ và xem điều kiện hạch toán theo luồng.
3. **C400** là bên bán cho khách ngoài và phát hành customer billing; **C500** là bên cấp hàng và phát hành intercompany billing cho C400 theo cấu hình.
4. **Không.** Doanh thu bán khách ngoài trong bài là 1.200.000 VND; doanh thu nội bộ 850.000 VND cần được xử lý phù hợp khi hợp nhất, tránh tính hai lần.
5. **Không**, nếu luồng chỉ có chuyển kho nội bộ bằng material document và không có giao dịch mua bán giữa hai pháp nhân.

**Ghi nhớ khi làm SAP Functional:** bắt đầu từ **pháp nhân, điểm đến của hàng và loại giao dịch**, sau đó theo **document flow**. Với STO, hòa giải **xuất → đang chuyển → nhận**; với intercompany sales, xác nhận **delivery → hóa đơn khách → hóa đơn nội bộ**; với cả hai, kiểm lại **định giá, FI/CO, thuế và đối tác nội bộ** theo từng company code, từng kỳ và bằng chứng chứng từ.
