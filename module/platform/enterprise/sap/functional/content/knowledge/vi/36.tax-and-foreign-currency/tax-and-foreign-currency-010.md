# Đối chiếu từng trường dữ liệu và tổng tiền trên hóa đơn điện tử mô phỏng với mẫu đã duyệt cho tình huống Việt Nam

> **Chương:** Thuế và ngoại tệ  
> **Module:** SAP_FUNCTIONAL — Cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch.  
> **Đối tượng:** Chuyên viên SAP FI/SD/MM, người kiểm thử tích hợp hóa đơn điện tử Việt Nam, kế toán thuế và người nghiệm thu quy trình phát hành.

**Giới hạn dữ liệu của bài học:** Không có tệp mẫu hóa đơn được phê duyệt thực tế hoặc bộ dữ liệu tình huống riêng được cung cấp. Để học viên vẫn thực hành được từ đầu đến cuối, bài này **tạo một mẫu tham chiếu nội bộ giả lập mang mã UAT-VN-EINV-01/BASE-V1 và quy ước coi đó là “mẫu đã duyệt” trong phạm vi bài tập**. Tên công ty, MST dạng ký hiệu, số hóa đơn, mã thuế, sản phẩm và số tiền đều là dữ liệu minh họa. Mẫu giả lập **không phải** mẫu hóa đơn đã được cơ quan thuế chấp thuận, không phải hồ sơ pháp lý và không được gửi lên môi trường thuế thật. Khi dự án có mẫu đã phê duyệt chính thức, phải thay toàn bộ baseline bằng đúng bản có version, người duyệt, ngày duyệt và dữ liệu chuẩn.

## 1. Mục tiêu học tập và tiêu chí đạt

Sau bài này, người học có thể:

1. Lập **ma trận đối chiếu từng trường** giữa baseline đã chốt, hóa đơn điện tử giả lập (dữ liệu có cấu trúc), bản thể hiện cho người đọc và chứng từ nguồn SAP.
2. Kiểm tra danh tính người bán/người mua, loại và ký hiệu hóa đơn, số và thời điểm lập, mô tả hàng hóa/dịch vụ, đơn vị, lượng, giá, giảm trừ, thuế suất, tiền thuế, tổng cộng, bằng chữ, chữ ký và trạng thái xử lý theo **điều kiện áp dụng**.
3. Tự tính lại từng dòng, tổng trước giảm giá, giảm giá, doanh thu tính thuế theo từng mức thuế suất, tổng thuế và tổng thanh toán; phát hiện trường hợp hóa đơn **tự cân đối số học nhưng vẫn khác mẫu đã duyệt**.
4. Truy vết sai lệch qua **SAP billing/FI document → eDocument/mapping → dữ liệu XML/payload → trạng thái xử lý → bản thể hiện**, xác định người xử lý.
5. Phân biệt kiểm tra bản **nháp/chưa phát hành**, bản **đã ký/phát hành**, bản **có mã** và **không có mã của cơ quan thuế**, tránh sửa trực tiếp dữ liệu đã phát hành.

**Nguyên tắc:** Một hóa đơn chỉ được nghiệm thu khi đồng thời đạt ba điều kiện:

- **Đúng nghiệp vụ:** nội dung khớp chứng từ nguồn và baseline đã duyệt cho tình huống.
- **Đúng phép tính:** từng dòng, từng nhóm thuế, tổng tiền và tiền bằng chữ nhất quán theo quy tắc làm tròn đã chốt.
- **Đúng hình thức/trạng thái pháp lý:** dữ liệu có cấu trúc, quy định trường bắt buộc theo loại hóa đơn, quy trình ký/truyền/nhận kết quả và điều kiện phát hành tương ứng.

## 2. Bối cảnh pháp lý Việt Nam tại thời điểm bài học

**Mốc thời gian: 16/12/2026.** Nghị định **254/2026/NĐ-CP** (ban hành 30/06/2026, có hiệu lực từ **01/07/2026**) quy định về hóa đơn điện tử, chứng từ điện tử theo Luật Quản lý thuế **108/2025/QH15**. Khi có hiệu lực, nghị định này thay thế Nghị định 123/2020/NĐ-CP và các quy định sửa đổi tương ứng của Nghị định 70/2025/NĐ-CP. Vì vậy, một kịch bản UAT cho hóa đơn lập **tháng 12/2026** phải kiểm tra theo khung 2026 và hướng dẫn đang áp dụng, không mặc định lấy checklist của giai đoạn trước 01/07/2026 làm chuẩn hiện hành.

Theo Điều 10 Nghị định 254/2026/NĐ-CP, các nhóm nội dung trên hóa đơn thường cần xem xét gồm: **tên và ký hiệu hóa đơn; số hóa đơn; thông tin người bán và người mua; tên hàng/dịch vụ, đơn vị tính, số lượng, đơn giá, thành tiền, thuế suất và tổng tiền thuế/tổng thanh toán; thời điểm lập và ký số; chữ ký; mã cơ quan thuế với loại hóa đơn có mã; thông tin giảm giá/khuyến mại/phí khi có**. Có những trường hợp hóa đơn hoặc nhóm người mua/loại giao dịch được phép có nội dung khác hoặc không bắt buộc đầy đủ mọi trường; phải đối chiếu điều kiện áp dụng trước khi đánh lỗi.

**Những điểm kiểm soát không được bỏ qua:**

- **Hóa đơn điện tử là dữ liệu điện tử**, không đồng nhất với ảnh chụp/PDF. Bản xem được phải phản ánh nhất quán dữ liệu điện tử đã ghi nhận và trạng thái thực tế.
- **Hóa đơn có mã cơ quan thuế** phải kiểm tra mã và kết quả cấp mã khi phát hành; không yêu cầu trường mã này trên mọi hóa đơn **không có mã**. Một bản nháp không có mã hoặc chữ ký chưa phải hóa đơn đã phát hành.
- **Chữ ký số của người mua không mặc nhiên bắt buộc** cho mọi hóa đơn điện tử. Kiểm tra chữ ký của chủ thể có nghĩa vụ theo loại hóa đơn và tình huống thực tế, cùng quy định ngoại lệ.
- **Thuế suất không được suy ra chỉ từ tên hàng**. Mã thuế từ SAP, phân loại mặt hàng và thời điểm áp dụng phải được kế toán thuế xác nhận; 0%, 5%, 8%, 10%, không chịu thuế và không phải kê khai không phải các cách diễn đạt đồng nghĩa.
- Nếu giao dịch hợp pháp phát sinh bằng **ngoại tệ**, cần kiểm tra đồng tiền, số tiền nguyên tệ và **tỷ giá thể hiện trên hóa đơn** theo quy định hiện hành; không tự coi tỷ giá hạch toán FI trong SAP là tỷ giá hóa đơn hợp lệ nếu chưa đối chiếu quy định.

**Nguồn pháp lý chính:** [Nghị định 254/2026/NĐ-CP — Cổng Thông tin điện tử Chính phủ](https://chinhphu.vn/?classid=1&docid=218689&pageid=27160&typegroupid=4), [hướng dẫn Điều 10](https://xaydungchinhsach.chinhphu.vn/huong-dan-noi-dung-phai-co-khi-lap-hoa-don-dien-tu-119260716103037061.htm), [hướng dẫn tỷ giá hóa đơn tháng 09/2026](https://baochinhphu.vn/huong-dan-the-hien-ty-gia-ngoai-te-tren-hoa-don-dien-tu-102260917105012709.htm). Kết luận áp dụng thực tế phải được bộ phận thuế/pháp chế xác nhận theo văn bản và hướng dẫn tại thời điểm phát hành.

## 3. Xác định đúng “mẫu đã duyệt” và bốn lớp đối chiếu

Trong một dự án SAP, cụm từ **mẫu đã duyệt** có thể bị dùng để chỉ một trong các thứ khác nhau:

| Lớp | Mô tả | Dùng để kiểm tra gì? |
|---|---|---|
| **Baseline nghiệp vụ đã ký duyệt** | Bảng dữ kiện/expected results có version, loại hóa đơn, điều kiện giao dịch, chính sách thuế và quy tắc làm tròn | **Giá trị và nội dung bắt buộc phải có** trong ca kiểm thử |
| **SAP source** | Billing document SD, FI journal/source document, master data BP/Business Partner, tax code/condition | Dữ liệu đầu nguồn thực tế đã có trước bước e-invoice |
| **Payload điện tử** | XML hoặc cấu trúc truyền tương ứng schema chính thức và hệ thống trung gian | Dữ liệu máy đọc được, định dạng, mã, tham chiếu, số tiền và kết quả kiểm tra |
| **Bản thể hiện và trạng thái** | Màn hình/PDF preview, chữ ký, eDocument status, mã CQT hoặc biên nhận khi áp dụng | Người xem có đọc đúng số; giao dịch đã thực sự phát hành/được xử lý chưa |

Tài liệu Word/PDF được một nhóm nghiệp vụ phê duyệt về **giao diện** có thể **không đủ** để làm baseline về thuế và phép tính. Baseline tốt nhất có tối thiểu: **mã ca, phiên bản, ngày hiệu lực, nguồn phê duyệt, tên và địa chỉ/MST, dòng hàng, thuế suất mỗi dòng, công thức chiết khấu, quy tắc làm tròn, kết quả tổng và quy tắc trạng thái**. Với dữ liệu nhạy cảm, lưu bản mẫu ở kho có quyền truy cập và gắn mã tham chiếu trong báo cáo UAT.

### 3.1. Quy tắc ưu tiên khi ba nguồn khác nhau

1. **Chứng từ nguồn SAP** cho biết dữ liệu giao dịch nào thực có, nhưng vẫn có thể sai master data, tax code hoặc điều kiện giá.
2. **Baseline đã duyệt** cho biết kết quả kỳ vọng của ca kiểm thử, nhưng phải xác nhận baseline phù hợp pháp luật và thực tế nghiệp vụ; không dùng baseline lỗi thời để ép hệ thống.
3. **Payload đã phát hành** là bằng chứng dữ liệu hóa đơn đã gửi/được xử lý; nếu phát hiện sai, phải dùng quy trình xử lý hóa đơn sai tương ứng, không âm thầm thay dữ liệu của bản đã phát hành.
4. **Bản PDF/preview** hỗ trợ kiểm tra trình bày, không thay việc kiểm tra payload và trạng thái gửi/nhận.

Nếu có xung đột, **ghi sai lệch và owner quyết định**. Không tự thay giá trị trong payload để “khớp mẫu đẹp” khi thông tin thực tế/luật không phù hợp.

## 4. Định nghĩa tình huống Việt Nam giả lập và mẫu baseline V1

### 4.1. Thông tin đầu vào của ca UAT

Giả sử Công ty **Bên Bán Minh Họa** bán ba loại hàng/dịch vụ cho **Bên Mua Minh Họa** tại Việt Nam, giao dịch nội địa, lập **hóa đơn giá trị gia tăng**, tính bằng **VND**, không có phí khác và không có điều chỉnh hóa đơn trước đó. Dữ liệu sau được **quy ước cố định như một baseline đã duyệt trong bài tập**, mã **UAT-VN-EINV-01/BASE-V1**. Ngày mô phỏng: **15/12/2026**.

| Trường baseline | Giá trị giả lập BASE-V1 | Ghi chú |
|---|---|---|
| Loại hóa đơn | Hóa đơn giá trị gia tăng | Không dùng cho hóa đơn bán hàng hoặc hóa đơn máy tính tiền trong ca này |
| Mẫu số, ký hiệu | `MAU_DEMO`, `KYHIEU_DEMO` | **Placeholder**, không phải mã hợp lệ để phát hành thật |
| Số hóa đơn | `00000042` | Giả sử là số đã cấp trong môi trường test; trong hệ thống thật kiểm tra quy tắc đánh số |
| Thời điểm lập theo nghiệp vụ mẫu | 15/12/2026, 10:15 (Asia/Ho_Chi_Minh) | Việc xác định thời điểm hợp pháp dựa trên bản chất giao dịch thực tế |
| Seller name | Công ty Bên Bán Minh Họa | Tên hoàn toàn giả lập |
| Seller tax ID | `MST_BAN_DEMO` | **Placeholder**, chỉ kiểm tra sự đồng nhất chuỗi; không dùng kiểm tra định dạng MST |
| Seller address | TP. Hồ Chí Minh, Việt Nam — địa chỉ mẫu | Trong UAT thật phải có địa chỉ chính thức |
| Buyer name | Công ty Bên Mua Minh Họa | Tên hoàn toàn giả lập |
| Buyer tax ID | `MST_MUA_DEMO` | **Placeholder**, không có giá trị kê khai |
| Buyer address | Hà Nội, Việt Nam — địa chỉ mẫu | Trong UAT thật phải có địa chỉ chính thức |
| Đồng tiền | VND | Quy ước tiền của bài tính không có phần thập phân |
| Hình thức thanh toán mô phỏng | Chuyển khoản | Thuộc yêu cầu hợp đồng/baseline; mức độ bắt buộc theo luật cần đánh giá riêng |
| Mã tham chiếu đơn bán hàng | `SO-UAT-001` | Tham chiếu nội bộ SAP; không mặc định là trường pháp lý bắt buộc |
| Mã chứng từ billing nguồn | `BILL-UAT-042` | Đối tượng truy vết SAP giả lập |
| Hóa đơn có/không mã CQT | Chế độ **có mã** trong tình huống giả định | Mã CQT chỉ có sau bước được cấp mã thành công |
| Trạng thái đang so | **DRAFT — chưa ký, chưa phát hành** | Chưa có chữ ký số/thời điểm ký/mã CQT trong bản nháp là phù hợp |
| Định dạng và làm tròn | Nhân lượng × đơn giá; trừ giảm giá trước VAT; làm tròn về đồng VND; tổng thuế theo nhóm suất | Các số trong ví dụ đều là số nguyên, không gây tranh chấp làm tròn |

Các chuỗi `*_DEMO` **không phải dữ liệu hợp lệ để đi qua cổng cơ quan thuế**, mà chỉ là khóa kiểm tra equality trong bài học. Bước kiểm thử schema, định danh và chữ ký thực phải dùng dữ liệu kiểm thử do nhà cung cấp e-invoice và đơn vị triển khai cấp trong môi trường không sản xuất.

### 4.2. Các dòng hàng trong baseline đã duyệt

Các mức **10% và 8% dưới đây là điều kiện giả định đã được kế toán thuế duyệt cho riêng ca học tập**; không khẳng định mặc định áp dụng cho những tên hàng/dịch vụ tương tự ngoài thực tế. Đơn vị là **VND**, ngoại trừ số lượng và thuế suất.

| Dòng | Mã / mô tả | ĐVT | SL | Đơn giá | Thành tiền trước CK | Chiết khấu | Tiền tính thuế | VAT | Tiền thuế |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | SENSOR-A — Thiết bị cảm biến loại A | cái | 4 | 2.500.000 | 10.000.000 | 500.000 | **9.500.000** | 10% | **950.000** |
| 2 | SERVICE-B — Dịch vụ bảo trì hệ thống B | lần | 3 | 4.000.000 | 12.000.000 | 0 | **12.000.000** | 8% | **960.000** |
| 3 | PART-C — Phụ kiện loại C | bộ | 2 | 1.200.000 | 2.400.000 | 200.000 | **2.200.000** | 10% | **220.000** |
| **Tổng** | | | | | **24.400.000** | **700.000** | **23.700.000** | | **2.130.000** |

**Phép tính độc lập để chốt baseline:**

- Dòng 1: `4 × 2.500.000 = 10.000.000`; tiền tính thuế `10.000.000 − 500.000 = 9.500.000`; VAT `9.500.000 × 10% = 950.000`.
- Dòng 2: `3 × 4.000.000 = 12.000.000`; không giảm trừ; VAT `12.000.000 × 8% = 960.000`.
- Dòng 3: `2 × 1.200.000 = 2.400.000`; tiền tính thuế `2.400.000 − 200.000 = 2.200.000`; VAT `2.200.000 × 10% = 220.000`.
- **Nhóm 10%:** cơ sở tính thuế `9.500.000 + 2.200.000 = 11.700.000`; VAT **1.170.000 VND**.
- **Nhóm 8%:** cơ sở tính thuế **12.000.000 VND**; VAT **960.000 VND**.
- **Tổng chưa thuế sau chiết khấu:** `24.400.000 − 700.000 = 23.700.000 VND`.
- **Tổng VAT:** `1.170.000 + 960.000 = 2.130.000 VND`.
- **TỔNG THANH TOÁN ĐÃ BAO GỒM VAT:** `23.700.000 + 2.130.000 = 25.830.000 VND`.
- **Bằng chữ:** *Hai mươi lăm triệu tám trăm ba mươi nghìn đồng.*

Kết quả **25.830.000 VND** là mốc bắt buộc của bài tập. Không sử dụng số **26.070.000 VND** từ dữ liệu lỗi ở phần sau làm đáp án chuẩn.

### 4.3. Hai chính sách giảm giá cần xác nhận khi dùng SAP

Trong bảng mẫu, chiết khấu **500.000** và **200.000 VND** đã được phân bổ **theo dòng trước khi tính VAT**. Ngoài thực tế, giảm giá có thể đến từ điều kiện giá trên SAP, ưu đãi toàn hóa đơn hoặc cơ chế khác. Với **header-level discount**, phải quy định rõ phân bổ vào dòng/nhóm thuế nào và làm tròn; không tùy ý trừ toàn bộ giảm giá vào dòng cuối nếu hóa đơn có nhiều thuế suất.

## 5. Dữ liệu hóa đơn điện tử mô phỏng cần kiểm tra

Giả sử bản `DRAFT-V2` được tạo từ mapping SAP sang payload, chưa ký, chưa truyền/nhận mã CQT. Các trường tương ứng BASE-V1 **giữ nguyên** trừ những điểm chủ ý sai sau:

| Trường trong DRAFT-V2 | Giá trị quan sát mô phỏng | Sai khác so BASE-V1 |
|---|---|---|
| `buyer.taxId` | `MST_MUA_SAI` | Khác `MST_MUA_DEMO` |
| `issuedAt` | **16/12/2026 10:15** | Chênh 1 ngày so tình huống được chốt 15/12 |
| itemNo=2, vatRate (dòng SERVICE-B) | **10%** | Đáng lẽ **8%** theo baseline của ca |
| itemNo=2, vatAmount | **1.200.000 VND** | Cao hơn **240.000 VND** |
| `vat.total` | **2.370.000 VND** | Cao hơn **240.000 VND** |
| `amount.payable` | **26.070.000 VND** | Cao hơn **240.000 VND** |
| `amount.payableInWords` | *Hai mươi sáu triệu không trăm bảy mươi nghìn đồng* | Khác BASE-V1; khớp sai tổng trên DRAFT-V2 |

Các dòng khác, mã/đơn vị/số lượng/đơn giá/chiết khấu được giả sử không đổi. DRAFT-V2 tính lại số tiền **nhất quán nội bộ** theo thuế suất **sai**: `23.700.000 + 2.370.000 = 26.070.000 VND`. Từ đó:

**Bộ kiểm tra chỉ cộng tổng từ payload sẽ báo PASS, nhưng kiểm tra so với mẫu đã duyệt phải báo FAIL.** Đây là lý do cần **ít nhất hai loại đối chiếu độc lập**: kiểm tra toán học nội bộ và kiểm tra dữ liệu theo approved baseline/SAP source.

Để không trộn thông tin kế toán với hiển thị, một payload khái niệm có thể được mô tả bằng cách ánh xạ:

~~~json
{
  "caseId": "UAT-VN-EINV-01",
  "state": "DRAFT",
  "buyer": {"taxId": "MST_MUA_SAI"},
  "issuedAt": "2026-12-16T10:15:00+07:00",
  "currency": "VND",
  "lines": [
    {"sku": "SENSOR-A", "quantity": 4, "unitPrice": 2500000, "discount": 500000, "vatRate": 10},
    {"sku": "SERVICE-B", "quantity": 3, "unitPrice": 4000000, "discount": 0, "vatRate": 10},
    {"sku": "PART-C", "quantity": 2, "unitPrice": 1200000, "discount": 200000, "vatRate": 10}
  ],
  "netAfterDiscount": 23700000,
  "vatTotal": 2370000,
  "payable": 26070000
}
~~~

**Đây là JSON mô tả kiểm thử, KHÔNG phải XML schema chính thức của Cục Thuế, không phải định dạng SAP standard và không được đưa vào hệ thống phát hành.** Chỉ những trường phù hợp với bản mô phỏng mới được lược kê; việc thiếu chữ ký số/mã CQT ở đây là do trạng thái DRAFT.

## 6. Ma trận đối chiếu từng trường, từng lớp

### 6.1. Header, chủ thể và kiểm soát phát hành

| STT | Trường cần đối chiếu | BASE-V1 / kỳ vọng của ca | DRAFT-V2 | Kết luận | Nguồn bằng chứng/ghi chú |
|---:|---|---|---|---|---|
| 1 | Loại hóa đơn | GTGT | GTGT | **PASS** | Loại chứng từ và luồng xuất hóa đơn |
| 2 | Ký hiệu mẫu số | `MAU_DEMO` | `MAU_DEMO` | **PASS dữ liệu demo** | Khi phát hành thật phải kiểm tra mã đúng quy chuẩn |
| 3 | Ký hiệu hóa đơn | `KYHIEU_DEMO` | `KYHIEU_DEMO` | **PASS dữ liệu demo** | Kiểm tra loại có/không mã CQT và kỳ ký hiệu |
| 4 | Số hóa đơn | `00000042` | `00000042` | **PASS dữ liệu demo** | Trong thực tế kiểm tra dãy số, trùng số, thời điểm cấp số |
| 5 | Thời điểm lập | 15/12/2026 10:15 (+07) | 16/12/2026 10:15 (+07) | **FAIL** | Tình huống chốt ngày 15/12; đối chiếu sự kiện giao hàng/dịch vụ |
| 6 | Tên người bán | Công ty Bên Bán Minh Họa | Giống baseline | **PASS** | Company code, dữ liệu pháp nhân và issuer profile |
| 7 | MST người bán | `MST_BAN_DEMO` | Giống baseline | **PASS chuỗi demo** | Dữ liệu thật phải đạt định dạng và thuộc đúng pháp nhân |
| 8 | Địa chỉ người bán | TP.HCM — địa chỉ mẫu | Giống baseline | **PASS demo** | Kiểm tra đầy đủ địa chỉ pháp lý khi chạy thật |
| 9 | Tên người mua | Công ty Bên Mua Minh Họa | Giống baseline | **PASS** | BP, sales order, billing party |
| 10 | MST người mua | `MST_MUA_DEMO` | `MST_MUA_SAI` | **FAIL** | Có thể do BP tax number, mapping hoặc nhập tay |
| 11 | Địa chỉ người mua | Hà Nội — địa chỉ mẫu | Giống baseline | **PASS demo** | BP và địa chỉ tại ngày chứng từ |
| 12 | Đồng tiền | VND | VND | **PASS** | SAP document currency và currency trong payload |
| 13 | Hình thức thanh toán | Chuyển khoản | Chuyển khoản | **PASS theo baseline** | Field theo hợp đồng, cấu hình; không đánh đồng mức bắt buộc theo luật |
| 14 | Số SO/billing nguồn | `SO-UAT-001`/`BILL-UAT-042` | Giống baseline | **PASS trace** | Field nội bộ nếu cấu hình xuất lên e-invoice |
| 15 | Chữ ký số của người bán | Chưa cần tại **DRAFT**; phải kiểm tra ở bước ký | Chưa có | **PASS DRAFT / PENDING ký** | Không được tuyên bố hóa đơn đã phát hành |
| 16 | Thời điểm ký số | Chưa có tại DRAFT | Chưa có | **PASS DRAFT / PENDING** | Sau ký kiểm tra dấu thời gian và chủ thể |
| 17 | Mã cơ quan thuế | Chưa có tại DRAFT; yêu cầu khi hoàn tất luồng **có mã** | Chưa có | **PASS DRAFT / PENDING cấp mã** | Không gán mã CQT giả để nâng trạng thái |
| 18 | Trạng thái eDocument | DRAFT, chưa phát hành | DRAFT | **PASS trạng thái** | Không đánh đồng “created” với “accepted” |

**Đọc đúng kết luận:** “PASS dữ liệu demo” chỉ nghĩa là **khớp chuỗi giả lập**. Nó **không** cho phép kết luận hóa đơn tuân thủ schema hay pháp luật. Mỗi trường còn cần đánh giá **sự áp dụng bắt buộc, định dạng/độ dài, giá trị được phép và tính hợp lệ tại thời điểm phát hành**.

### 6.2. Dòng hàng, chiết khấu và thuế

| STT | Dòng / trường | Kỳ vọng BASE-V1 | DRAFT-V2 | Kết luận |
|---:|---|---:|---:|---|
| 19 | SENSOR-A — mã, mô tả, ĐVT | SENSOR-A / Thiết bị cảm biến loại A / cái | Giống baseline | **PASS** |
| 20 | SENSOR-A — lượng × giá | 4 × 2.500.000 | Giống baseline | **PASS** |
| 21 | SENSOR-A — tiền trước CK, CK, sau CK | 10.000.000 / 500.000 / **9.500.000** | Giống baseline | **PASS** |
| 22 | SENSOR-A — suất VAT, VAT | 10%, **950.000** | 10%, 950.000 | **PASS** |
| 23 | SERVICE-B — mã, mô tả, ĐVT | SERVICE-B / Dịch vụ bảo trì hệ thống B / lần | Giống baseline | **PASS** |
| 24 | SERVICE-B — lượng × giá | 3 × 4.000.000 | Giống baseline | **PASS** |
| 25 | SERVICE-B — tiền trước CK, CK, sau CK | 12.000.000 / 0 / **12.000.000** | Giống baseline | **PASS** |
| 26 | **SERVICE-B — VAT rate** | **8%** | **10%** | **FAIL — sai mã thuế/mapping hoặc nguồn** |
| 27 | **SERVICE-B — VAT amount** | **960.000** | **1.200.000** | **FAIL — chênh +240.000** |
| 28 | PART-C — mã, mô tả, ĐVT | PART-C / Phụ kiện loại C / bộ | Giống baseline | **PASS** |
| 29 | PART-C — lượng × giá | 2 × 1.200.000 | Giống baseline | **PASS** |
| 30 | PART-C — tiền trước CK, CK, sau CK | 2.400.000 / 200.000 / **2.200.000** | Giống baseline | **PASS** |
| 31 | PART-C — suất VAT, VAT | 10%, **220.000** | 10%, 220.000 | **PASS** |

Một phép so chỉ xem **mã sản phẩm và tiền ròng** ở 3 dòng sẽ báo không có sai khác; nhưng thuế suất dòng 2 thay đổi khiến kết quả cuối sai. Vì vậy cần lưu **tax code nguồn SAP, rate resolved, tax base, tax amount** và mã phân loại hàng/dịch vụ tương ứng cho từng dòng.

### 6.3. Tổng theo thuế suất và giá trị thanh toán

| STT | Chỉ tiêu | BASE-V1 (VND) | DRAFT-V2 (VND) | Sai lệch DRAFT − BASE |
|---:|---|---:|---:|---:|
| 32 | Tổng trước chiết khấu | 24.400.000 | 24.400.000 | 0 |
| 33 | Tổng chiết khấu | 700.000 | 700.000 | 0 |
| 34 | Tổng tiền trước thuế sau CK | 23.700.000 | 23.700.000 | 0 |
| 35 | Tax base nhóm 10% | 11.700.000 | **23.700.000** | **+12.000.000 chuyển nhóm** |
| 36 | Tax base nhóm 8% | 12.000.000 | **0** | **−12.000.000 chuyển nhóm** |
| 37 | VAT nhóm 10% | 1.170.000 | **2.370.000** | +1.200.000 |
| 38 | VAT nhóm 8% | 960.000 | **0** | −960.000 |
| 39 | **Tổng VAT** | **2.130.000** | **2.370.000** | **+240.000** |
| 40 | **Tổng thanh toán** | **25.830.000** | **26.070.000** | **+240.000** |
| 41 | Tiền bằng chữ | Hai mươi lăm triệu tám trăm ba mươi nghìn đồng | Hai mươi sáu triệu không trăm bảy mươi nghìn đồng | Khác |

**Ba phép kiểm độc lập phải cùng đạt:**

1. **Chi tiết nội bộ:** `sum(line.qty × line.unitPrice − line.discount)` = `header.net`, và thuế nhóm = tổng thuế các dòng nhóm ấy.
2. **Tổng hóa đơn nội bộ:** `header.net + sum(header.taxByRate) + khoản điều chỉnh hợp lệ = header.payable`, cùng quy tắc tiền bằng chữ.
3. **Mẫu đã duyệt và nguồn SAP:** **cùng từng dòng, cùng suất thuế, cùng nhóm thuế, cùng tổng 25.830.000 VND**. DRAFT-V2 **đạt (1), (2) nhưng trượt (3)**.

## 7. Kiểm tra số học và độ chính xác làm tròn

### 7.1. Quy tắc cơ bản

Với dòng `i`, trong ví dụ không có phụ phí:

~~~text
gross_i      = quantity_i * unit_price_i
net_i        = gross_i - discount_i
tax_i        = round_to_currency(net_i * tax_rate_i)
base_rate_r  = sum(net_i       for lines with rate r)
tax_rate_r   = sum(tax_i       for lines with rate r)
net_total    = sum(net_i)
tax_total    = sum(tax_rate_r)
payable      = net_total + tax_total
~~~

Nếu doanh nghiệp tính thuế **sau khi gộp taxable base theo suất** thay vì làm tròn từng dòng, phải xác nhận quy tắc phù hợp định dạng và quy định áp dụng, rồi khóa phương pháp cho ca kiểm thử. Không trộn hai phương pháp làm tròn để chọn kết quả đẹp hơn. Dùng phép tính **decimal** (hoặc số nguyên đơn vị nhỏ nhất) khi viết chương trình kiểm tra; tránh sai số nhị phân của floating point khi nhiều dòng có số lẻ.

### 7.2. Tolerances và ký tự định dạng

- Bài mẫu dùng **VND nguyên đồng** và phép tính tròn, vì vậy kỳ vọng **sai lệch số học = 0 VND**. Không tự thêm dung sai 1–10.000 VND để bỏ qua lỗi VAT.
- Một hệ thống có đơn giá nhiều chữ số thập phân có thể ghi lượng × đơn giá với độ chính xác khác số thể hiện trên PDF. Phải xác nhận **currency decimals, condition base, rounding rule, tax procedure và interface mapping**; điều tra sai lệch nhỏ có quy tắc.
- Chuỗi `25.830.000` trong bối cảnh Việt Nam dùng dấu chấm làm dấu phân nhóm nghìn, nhưng payload có thể truyền **`25830000`** ở dạng số. **So sánh giá trị số đã chuẩn hóa**, không chỉ so ký tự sau khi định dạng.
- Trước khi so chữ, chuẩn hóa khoảng trắng/ký tự Unicode hợp lý và quy tắc diễn đạt được duyệt; không xóa bỏ **khác biệt số tiền thực** bằng cách bỏ qua phần tiền bằng chữ.
- VAT **0%**, **không chịu thuế**, **không kê khai** và **được miễn/giảm theo chính sách** cần map thành **phân loại đúng**, không thay tất cả bằng số 0 rồi coi là tương đương.

## 8. Luồng tích hợp SAP và điểm phát sinh sai lệch

~~~mermaid
flowchart TD
    A["Master data: company code/BP, tax IDs, địa chỉ"] --> D["SAP source: SD billing hoặc FI source document"]
    B["Đơn bán, giao hàng, pricing conditions, tax code"] --> D
    C["Ngày, currency, nguyên tệ/tỷ giá và tax procedure"] --> D
    D --> E["eDocument + mapping / provider integration"]
    E --> F["Payload XML/dữ liệu điện tử ở trạng thái DRAFT"]
    F --> G["Đối chiếu BASE-V1: field + amounts + schema"]
    G --> H{"Tất cả điều kiện đạt?"}
    H -- "Không" --> I["Tạo lỗi UAT, sửa nguồn hoặc mapping rồi tạo lại DRAFT"]
    I --> D
    H -- "Có" --> J["Phê duyệt phát hành theo quy trình"]
    J --> K["Ký số và gửi / cấp mã CQT nếu áp dụng"]
    K --> L["Theo dõi trạng thái, archive XML + chứng cứ"]
~~~

SAP S/4HANA có chức năng **Document and Reporting Compliance** (DRC) tại các edition/phạm vi hỗ trợ, cho phép sinh và giám sát **eDocuments** từ source documents như customer invoices. Tùy dự án, quá trình truyền hóa đơn Việt Nam có thể thông qua **tích hợp đối tác nhà cung cấp dịch vụ**. Không giả định mọi hệ thống SAP đều đã triển khai DRC, có cùng app, cùng XML hoặc tự động kết nối cơ quan thuế. Kiểm thử phải xem **integration architecture và mapping thực tế**.

| Nguồn SAP | Trường có thể cấp cho e-invoice | Đối chiếu quan trọng |
|---|---|---|
| **Company code / seller legal entity** | Tên, MST, địa chỉ pháp nhân | Đúng đơn vị phát hành, khác với địa chỉ ship-from nếu quy định không cho |
| **BP/customer master / sales documents** | Người mua, MST, địa chỉ, thông tin thanh toán | Đúng invoice recipient/tax subject; không nhầm ship-to |
| **SD billing item / FI source item** | Mã hàng, mô tả, UoM, số lượng, giá | Không mất dòng hoặc gộp nhầm, chuyển UoM đúng |
| **Pricing conditions/discount** | Gross, item/header discount, net value | Không chiết khấu hai lần; phân bổ theo nhóm thuế đúng |
| **Tax code/tax procedure** | VAT classification, taxable base, amount | Không ánh xạ mọi SAP tax code thành 10% |
| **Posting/billing timestamps** | Ngày sự kiện, ngày ghi sổ, ngày lập hóa đơn | Xác định trường thời điểm đúng theo quy định, không lấy bừa posting date |
| **Document currency/exchange rate** | VND/ngoại tệ, tỷ giá và tiền quy đổi nếu yêu cầu | Phân biệt tỷ giá hóa đơn với tỷ giá hạch toán |
| **eDocument/integration mapping** | Mẫu/ký hiệu, số, định dạng, signature/states | Version mapping, response log, idempotency |
| **FI journal/AR** | Doanh thu, VAT output, công nợ khách hàng | So theo base/tax/gross và thời điểm; không thay thế điều kiện pháp lý hóa đơn |

### 8.1. Cách xác định nguồn của sai khác

- **SAP source sai ngay từ đầu** (ví dụ tax code 10% cho SERVICE-B): cần xem điều kiện giá, product tax classification, BP, tax determination, dữ liệu tạo billing và approval của kế toán thuế.
- **SAP source đúng nhưng payload sai**: ưu tiên kiểm tra **mapping, transform, tax code table, currency/rounding, provider adapter** và version triển khai.
- **Payload đúng nhưng PDF hiển thị sai**: kiểm tra template render, locale, format tax group, tiền bằng chữ, xử lý dấu và fonts; không tự đổi source tax amount để khớp PDF.
- **Payload và PDF đúng nhưng trạng thái chưa hoàn tất**: xem log gửi, mã phản hồi, ký số, token/certificate, kết quả cấp mã và retry. **Không phát hành lại mù quáng** khi đã có giao dịch gửi thành công.

## 9. Phân biệt DRAFT, ISSUED và tính pháp lý của hóa đơn

| Trạng thái nghiệp vụ (tên minh họa) | Kiểm tra chính | Không được suy ra |
|---|---|---|
| **DRAFT/PREVIEW** | Đủ trường nghiệp vụ và các phép tính; chưa phát hành | Chữ ký/mã CQT chưa có là lỗi bắt buộc |
| **READY_FOR_ISSUE** | Đã đạt kiểm thử và có phê duyệt đúng role | Chắc chắn cơ quan thuế đã cấp mã |
| **SIGNED** | Chữ ký số, chứng thư số, thời điểm ký trong điều kiện bắt buộc | Đã được đối tác/thuế nhận thành công |
| **SUBMITTED/PROCESSING** | ID gửi/response, tránh gửi trùng | Hóa đơn đã được cấp mã hoặc hoàn tất |
| **ISSUED/ACCEPTED** | Bằng chứng chấp nhận/cấp mã đối với luồng áp dụng, số hóa đơn và dữ liệu lưu trữ | Có thể thay bất kỳ field nào trong XML đã phát hành |
| **REJECTED/ERROR** | Mã lỗi, bản gửi, timestamp, trạng thái xác nhận cuối | Có thể bỏ qua phiên gửi trước mà không đối soát |
| **ADJUSTED/REPLACED/CANCELLED** | Loại xử lý, số và liên kết hóa đơn gốc, lý do theo quy định | Chỉ sửa bản PDF đã đủ để hợp thức dữ liệu |

Tên trạng thái trên khác nhau theo SAP release, DRC, nhà cung cấp e-invoice, định dạng và loại hóa đơn; bảng chỉ minh họa **ý nghĩa kiểm soát**. Phải lưu **cả trạng thái SAP và trạng thái hệ thống nhận/cơ quan thuế khi áp dụng**, với timestamp và reference ID. Bản render có QR code cũng không tự chứng minh mã CQT hoặc chữ ký hợp lệ; cần kiểm tra nguồn dữ liệu và phương thức xác thực được chấp thuận.

## 10. Quy trình xử lý phát hiện sai, có và chưa phát hành

### 10.1. Nếu mới là bản nháp DRAFT-V2

Đây là trường hợp của bài thực hành; chưa có hóa đơn pháp lý đã phát hành. Cách xử lý được phép theo quy trình UAT:

1. **Ngừng đưa DRAFT-V2 vào luồng ký/gửi** vì đã có các lỗi xác định được.
2. Tạo defect log theo trường và mã nguồn: `BUYER_TAX_ID`, `ISSUE_DATE`, `SERVICE_B_VAT_RATE`, `VAT_TOTAL`, `PAYABLE`.
3. Kiểm tra với **SAP source**: billing item SERVICE-B đang có mức **8%** hay **10%**? Nếu nguồn đã 10%, owner thuộc vùng xác định thuế/dữ liệu nguồn; nếu nguồn 8% nhưng payload là 10%, owner thuộc mapping/provider.
4. Kiểm tra dữ liệu BP người mua, company code, ngày sự kiện. Chỉ sửa nơi có nguyên nhân, không chỉnh tay XML giả lập như một giải pháp lâu dài.
5. Tạo lại **DRAFT-V3** theo cơ chế được hỗ trợ; đối chiếu lại **từng trường, tổng theo suất thuế, PDF preview và status**.
6. Lưu **trước/sau**, nguyên nhân, số phiên bản test, người phê duyệt sửa và thời gian kiểm tra.

### 10.2. Nếu hóa đơn đã ký/phát hành

Khi đã có hóa đơn hợp lệ được phát hành, phải phân loại sai sót theo **quy trình xử lý hóa đơn điện tử sai/điều chỉnh/thay thế** áp dụng tại thời điểm xử lý. Không thể coi việc thay XML/PDF trong kho lưu trữ là cách sửa hóa đơn hợp pháp. Bộ phận thuế và nhà cung cấp giải pháp phải xác định trường hợp nào được điều chỉnh hoặc thay thế, chứng từ liên kết hóa đơn gốc, yêu cầu thông báo và trạng thái xử lý; phía SAP còn cần chứng từ nghiệp vụ phù hợp (credit memo/debit memo/correction, reversal nếu được phép).

| Tình trạng | Hành động kiểm soát | Bằng chứng |
|---|---|---|
| Chưa ký và chưa gửi | Sửa nguồn/mapping và tái sinh draft | Defect + kết quả UAT mới |
| Đã ký nhưng chưa xác định bên nhận xử lý | Xác minh response và trạng thái cuối trước khi retry | Request ID, timestamp, response/status |
| Đã phát hành và có sai sót | Áp dụng quy trình điều chỉnh/thay thế theo quy định, không sửa âm thầm | Hóa đơn gốc, chứng từ điều chỉnh/thay thế, quan hệ tham chiếu |
| SAP billing bị hủy sau khi hóa đơn đã phát hành | Đánh giá riêng luồng hủy/chỉnh trên hệ thống hóa đơn, tránh mất liên kết | Cặp SAP source–eDocument, cancellation/correction reference |
| Gửi lại sau lỗi mạng | Kiểm tra idempotency/duplicate handling theo provider | Request ID, provider invoice ID, số hóa đơn, CQT status |

**Không kết luận “sửa xong” dựa trên một bản PDF mới xuất ra**; kiểm tra trạng thái, dữ liệu điện tử, liên kết với hóa đơn gốc và chứng từ kế toán tương ứng.

## 11. Mở rộng cho ngoại tệ và thuế suất khác nhau

Mẫu chính BASE-V1 dùng VND, nên **không phát sinh tỷ giá**. Tuy nhiên đây là chương **Thuế và ngoại tệ**, vì vậy cần hiểu cách kiểm tra khi giao dịch hợp pháp được lập bằng ngoại tệ.

Theo hướng dẫn về Nghị định 254/2026/NĐ-CP và Công văn **6810/CT-QLNT ngày 14/09/2026**, với giao dịch được phép phát sinh bằng ngoại tệ, đơn giá, thành tiền, tổng thuế theo thuế suất và tổng thanh toán được thể hiện bằng ngoại tệ, đồng thời hóa đơn phải thể hiện tỷ giá quy đổi với VND theo quy định áp dụng; có ngoại lệ đối với trường hợp được khai/nộp thuế bằng ngoại tệ theo pháp luật. **Không tự động lấy tỷ giá OB08 hoặc tỷ giá ngày thanh toán** làm tỷ giá thuế/hóa đơn khi chưa xác nhận phương pháp hợp pháp cho nghiệp vụ.

### Mini-case ngoại tệ độc lập với BASE-V1

Giả sử nghiệp vụ riêng khác, **được phép** xuất hóa đơn bằng USD:

| Thuộc tính | Số liệu giả lập | Câu hỏi kiểm tra |
|---|---:|---|
| Đơn giá | 500,00 USD | Hóa đơn thể hiện đúng ngoại tệ USD? |
| Số lượng | 2 | Có cùng đơn vị và lượng trên SAP source? |
| Thành tiền chưa thuế | **1.000,00 USD** | 2 × 500,00 đúng không? |
| Thuế suất giả định đã xác nhận | 10% | Đúng phân loại hàng và thời điểm? |
| VAT | **100,00 USD** | 1.000 × 10%? |
| Thanh toán | **1.100,00 USD** | 1.000 + 100? |
| Tỷ giá giả định trong bài | **25.400 VND/USD** | Có đúng loại tỷ giá và ngày dùng theo quy định không? |
| Tổng thanh toán quy đổi để tự kiểm tra | **27.940.000 VND** | 1.100 × 25.400; **không mặc định phải hiển thị tổng này trong mọi trường hợp** |

Điểm cần đối soát: **currency code**, độ chính xác của ngoại tệ, nguồn và ngày hiệu lực tỷ giá, currency conversion factor, số tiền thuế trong nguyên tệ và giá trị quy đổi theo nghĩa vụ kê khai, tax code và bút toán FI. Sự chênh lệch giữa invoice amount theo USD và khoản phải thu quy đổi trên FI theo một tỷ giá khác **không tự động là lỗi**; xem các quy tắc kế toán ngoại tệ, transaction date, currency types, exchange-rate difference và bản chất so sánh trước khi kết luận.

**Không cộng các con số của mini-case USD vào 25.830.000 VND của BASE-V1.** Đây là **hai ví dụ độc lập**.

## 12. Quy tắc kiểm thử theo thứ tự ưu tiên

### 12.1. Thứ tự thực hiện một vòng kiểm tra

1. **Xác định baseline:** version, người chịu trách nhiệm duyệt, ngày duyệt, company code, loại hóa đơn, tình huống và kịch bản thuế.
2. **Khóa dữ kiện nguồn:** customer/buyer BP, company code/seller, source billing/FI document, dòng hàng, tax conditions, exchange rate nếu có, source creation/posting timestamps.
3. **Tạo eDocument DRAFT:** giữ request ID, payload ID, integration mapping version, environment và timestamp.
4. **So header:** từng trường theo nhóm danh tính, định danh, ngày, loại hóa đơn, currency, thanh toán, tham chiếu.
5. **So detail:** từng dòng theo khóa `sourceItemId`, không dùng chỉ vị trí hiển thị; check item code, description, UoM, quantity, unit price, discount, taxable base, VAT rate/amount.
6. **Tính độc lập và so totals:** nhóm theo tax rate/classification, tổng trước giảm, net, thuế, gross, tiền bằng chữ; đối chiếu cả XML và PDF.
7. **Kiểm tra điều kiện pháp lý theo state:** draft khác signed/issued; có mã khác không mã; loại hóa đơn khác nhau có ngoại lệ field.
8. **Ghi defect và retest:** class lỗi, expected/actual, source evidence, owner, priority, business impact, điều kiện hoàn thành.
9. **Nghiệm thu:** ký biên bản chỉ khi các ca bắt buộc đạt và có bằng chứng source → payload → rendered view → trạng thái.

### 12.2. Phân loại kết quả để tránh “PASS giả”

| Kết quả | Khi nào dùng? | Ví dụ |
|---|---|---|
| **PASS** | Giá trị, phép tính và điều kiện áp dụng đều đáp ứng baseline | Dòng SENSOR-A có 9,5 triệu cơ sở và 950 nghìn VAT |
| **FAIL_DATA** | Sai giá trị nội dung nhưng công thức có thể vẫn nhất quán | MST người mua `MST_MUA_SAI` |
| **FAIL_TAX** | Sai phân loại hoặc mức thuế, ảnh hưởng tổng | SERVICE-B 10% thay 8% |
| **FAIL_ARITHMETIC** | Số tiền không cộng đúng ngay trong payload | Tổng 26.060.000 khi net+tax = 26.070.000 |
| **FAIL_FORMAT** | Field không tuân thủ độ dài/định dạng/chữ ký/schema theo yêu cầu | MST placeholder đi vào luồng phát hành thật |
| **FAIL_STATUS** | Thiếu bằng chứng phát hành/ký/cấp mã hoặc gửi trùng | Trạng thái SAP “sent” nhưng provider reject |
| **PENDING** | Chưa đến giai đoạn bắt buộc xuất hiện dữ liệu | DRAFT chưa có mã cơ quan thuế |
| **N/A** | Trường không áp dụng với loại hóa đơn/đối tượng đã xác minh | Không có tỷ giá với BASE-V1 bằng VND |

Lỗi **FAIL_DATA** và **FAIL_TAX** không nên bị che bằng “PDF đúng mẫu”. Với kiểm thử tự động, nên tạo báo cáo **field path + expected + actual + normalized value + result + source ID + mapping version**.

### 12.3. Các tình huống biên cần có trong bộ test thật

- **Chiết khấu header** phải phân bổ qua nhiều thuế suất; không lấy tổng thuế bằng `total_net × một tax rate duy nhất`.
- **Giá lẻ/SL thập phân:** quy định mức precision, rounding và ngăn sai lệch cộng dồn.
- **Hàng trả/credit, điều chỉnh giá:** số tiền âm hoặc điều chỉnh phải theo quy trình hợp lệ; không mặc định có thể dùng hóa đơn thường với đơn giá âm.
- **Dữ liệu BP thay đổi:** địa chỉ/MST tại ngày phát hành và nguồn lấy dữ liệu phải nhất quán; tránh thay nội dung của hóa đơn lịch sử.
- **Hai hệ thống đánh số:** SAP source document number và số hóa đơn điện tử pháp lý là các khóa khác nhau; lưu mapping thay vì so bằng nhau.
- **Retry sau timeout:** provider có thể đã nhận hóa đơn dù SAP chưa có response; check trạng thái trước khi resend.
- **Tiền tệ:** VND/ngoại tệ, mức làm tròn và tỷ giá đúng quy định; tránh lỗi nhân/chia ngược hệ số.
- **Thuế đặc thù:** hàng 0%, không chịu thuế, miễn giảm, khuyến mại, phụ phí, thuế khác hoặc hóa đơn điều chỉnh phải có bộ dữ liệu riêng; không ép vào một mẫu GTGT 3 dòng.

## 13. Bộ ca kiểm thử tích hợp (UAT)

| Mã ca | Given — dữ liệu đầu vào | When — bước kiểm tra | Then — kết quả phải đạt |
|---|---|---|---|
| **VN-EINV-01** | BASE-V1 tồn tại, trạng thái khóa version | Tạo DRAFT-V1 đúng toàn bộ dữ liệu | Header/detail/totals đúng; tổng **25.830.000 VND**, chưa có mã CQT do DRAFT |
| **VN-EINV-02** | Buyer MST ở nguồn chuẩn là `MST_MUA_DEMO` | Map thành `MST_MUA_SAI` | **FAIL_DATA**, nêu field path và owner; không qua duyệt |
| **VN-EINV-03** | Ngày nghiệp vụ mẫu 15/12/2026 | DRAFT xuất 16/12/2026 | **FAIL_DATA**; xác minh quy tắc thời điểm trước khi sửa |
| **VN-EINV-04** | SERVICE-B có suất 8% trong BASE-V1 | Payload xuất 10% | **FAIL_TAX**, tăng VAT **240.000 VND** |
| **VN-EINV-05** | Payload có thuế 2.370.000, net 23.700.000 | Payload tổng = 26.070.000 | **PASS số học nội bộ nhưng FAIL baseline** |
| **VN-EINV-06** | Như ca 05 | Cố ý ghi tổng = 26.060.000 | **FAIL_ARITHMETIC** vì lệch **10.000 VND** |
| **VN-EINV-07** | Dòng 1 giảm giá 500.000 trước VAT | Kiểm tra giá ròng và VAT | Net 9.500.000; VAT 950.000; không cộng discount hai lần |
| **VN-EINV-08** | Các dòng thuộc hai nhóm 10%/8% | Gộp và so tổng thuế theo nhóm | 10%: 1.170.000; 8%: 960.000; VAT tổng 2.130.000 |
| **VN-EINV-09** | DRAFT đúng 25.830.000 | Hiển thị tiền bằng chữ sai số | **FAIL_DATA/FORMAT** theo quy tắc; không lấy PDF làm nguồn thay số |
| **VN-EINV-10** | DRAFT chưa ký và chưa gửi | Kiểm tra mã CQT/chữ ký | **PENDING** cho bước phát hành; không giả định đã được cấp mã |
| **VN-EINV-11** | Bản phát hành theo luồng có mã, dữ liệu test hợp lệ | Ký/gửi và nhận response hợp lệ | Có bằng chứng ký và cấp mã, trạng thái, timestamp, ID nhận; kiểm tra schema thật |
| **VN-EINV-12** | DRAFT đúng payload, PDF hiển thị thuế sai | So PDF với payload | **FAIL trình bày**; sửa rendering, không đổi nguồn thuế đúng |
| **VN-EINV-13** | Có lỗi mạng khi gửi | Gửi lại theo cơ chế tích hợp | Không phát hành trùng; có request ID, tra cứu response cuối |
| **VN-EINV-14** | Hóa đơn đã phát hành, phát hiện sai MST | Áp dụng quy trình xử lý hóa đơn sai được phê duyệt | Có chứng từ điều chỉnh/thay thế hợp lệ và reference, giữ lịch sử bản gốc |
| **VN-EINV-15** | Mini-case ngoại tệ USD độc lập | Kiểm tra tiền nguyên tệ/tỷ giá | 1.100,00 USD; kiểm tra tỷ giá và số tiền quy đổi theo quy định; không trộn với BASE-V1 |
| **VN-EINV-16** | Source SD đã đúng 8%, eDocument sai 10% | So source tax code, mapping và payload | Khoanh lỗi ở mapping/integration, chứng minh bằng trace |
| **VN-EINV-17** | Source billing có 3 item, payload có 2 item vì gộp | So khóa dòng nguồn | Báo **FAIL_DATA**; không chấp nhận dù tổng tiền vô tình bằng |
| **VN-EINV-18** | BP/địa chỉ đã cập nhật sau phát hành | Tra hóa đơn lịch sử | Dữ liệu đã phát hành được bảo toàn; thay đổi master không sửa ngược hóa đơn lịch sử |

**Mỗi UAT phải ghi:** mã ca và BASE version, SAP source doc, eDocument ID, provider response/ID khi có, field path, giá trị expected/actual, phép tính, trạng thái, ảnh hoặc payload chứng minh, người chịu trách nhiệm, kết quả retest và người phê duyệt. Không gửi dữ liệu định danh giả lập của bài lên cơ quan thuế thật.

## 14. Bài thực hành tự kiểm tra

### Phần A — Phát hiện sai sót

Với BASE-V1 và DRAFT-V2 đã trình bày, hãy trả lời:

1. Có bao nhiêu **nguồn lỗi gốc độc lập** thấy ngay trên dữ liệu mô phỏng? Phân biệt nguồn lỗi với các ô tổng tiền sai **phái sinh**.
2. DRAFT-V2 có vượt qua phép kiểm `net_total + tax_total = payable` không? Có đủ điều kiện nghiệm thu không?
3. Giá trị VAT của SERVICE-B nếu đúng baseline 8% là bao nhiêu? Nếu sai 10% thì cao hơn bao nhiêu?
4. Cơ sở chịu VAT 10% và 8% của BASE-V1 lần lượt là bao nhiêu?
5. Tổng thuế, tổng thanh toán và số tiền bằng chữ đúng của BASE-V1 là gì?
6. Thiếu mã cơ quan thuế trên DRAFT có mã trong tình huống này nên là PASS, FAIL hay PENDING?
7. Nếu BP buyer đúng trong SAP nhưng khác trong payload, cần kiểm tra lớp nào đầu tiên?

### Phần B — Nêu quy tắc kiểm chứng

1. Vì sao một bản PDF trông đúng mẫu không đủ chứng minh hóa đơn đã phát hành hợp lệ?
2. Sau khi hóa đơn đã phát hành mà phát hiện sai MST người mua, có thể sửa trực tiếp XML lưu trữ để bỏ lỗi không?
3. Nếu hóa đơn ngoại tệ là **1.100 USD**, tỷ giá kiểm thử **25.400 VND/USD**, giá trị quy đổi tính tay bằng bao nhiêu?
4. Khi hai dòng áp dụng thuế suất khác nhau, tại sao `totalNet × 10%` có thể cho số thuế sai?

<details>
<summary><strong>Đáp án và giải thích để đối chiếu</strong></summary>

**Phần A**

1. Có **ba trường nguồn sai độc lập** được đưa vào giả lập: **MST người mua**, **thời điểm lập**, **thuế suất SERVICE-B**. Tiền thuế dòng 2, tổng VAT, tổng phải trả và tiền bằng chữ bị thay đổi theo **lỗi thuế suất**, không tính là bốn nguyên nhân gốc khác nhau.
2. **Có**, vì `23.700.000 + 2.370.000 = 26.070.000`; nhưng **không được nghiệm thu**, do vi phạm BASE-V1 và sai MST/ngày.
3. `12.000.000 × 8% = 960.000`; nếu 10% thì là `1.200.000`, cao hơn **240.000 VND**.
4. Nhóm **10%: 11.700.000 VND**; nhóm **8%: 12.000.000 VND**.
5. VAT **2.130.000 VND**, thanh toán **25.830.000 VND**; *Hai mươi lăm triệu tám trăm ba mươi nghìn đồng*.
6. **PENDING** ở bước phát hành/cấp mã; không phải sai ở trạng thái DRAFT.
7. Kiểm tra **mapping/integration/provider payload**, đối chiếu eDocument mapping version và dữ liệu truyền sang vendor.

**Phần B**

1. PDF chỉ là một biểu diễn. Cần kiểm tra payload có cấu trúc, chữ ký/trạng thái, mã CQT khi áp dụng và liên kết dữ liệu với source document.
2. **Không**. Phải xử lý theo quy trình pháp lý về hóa đơn sai/điều chỉnh/thay thế, lưu liên kết hóa đơn gốc và chứng từ SAP tương ứng.
3. `1.100 × 25.400 = 27.940.000 VND`, chỉ là phép tính minh họa; tỷ giá có hợp lệ hay không phải xác minh riêng.
4. Vì tax base phải **phân nhóm theo đúng VAT classification/rate**, sau khi xử lý giảm trừ; trong BASE-V1 nhóm 8% có cơ sở 12 triệu nên áp 10% cho cả tổng sẽ làm VAT cao thêm.

</details>

## 15. Checklist cuối cùng cho SAP Functional

Trước khi ký nghiệm thu e-invoice cho tình huống Việt Nam, người kiểm thử cần trả lời được:

- [ ] Đã có **mẫu baseline thực sự được phê duyệt** (hoặc ghi rõ chỉ là BASE-V1 giả lập của bài) với version, tax assumptions, expected totals và người chịu trách nhiệm chưa?
- [ ] Đã xác minh **loại hóa đơn, mô hình có/không mã CQT, thời điểm lập**, dữ liệu người bán/người mua và ngoại lệ trường bắt buộc theo quy định áp dụng chưa?
- [ ] Tên, MST, địa chỉ, số/ký hiệu, đồng tiền, ngày, phương thức thanh toán và reference có khớp từng giá trị không?
- [ ] Có so **từng dòng** theo mã/khóa nguồn, số lượng, đơn vị, đơn giá, giảm giá, taxable base, tax code/rate và tax amount không?
- [ ] VAT đã được **gom đúng theo từng thuế suất/nhóm thuế**, tính độc lập và không bỏ sót/nhân đôi khoản chiết khấu chưa?
- [ ] Tổng trước chiết khấu **24.400.000**, chiết khấu **700.000**, net **23.700.000**, VAT **2.130.000** và tổng **25.830.000 VND** đúng với BASE-V1 chưa?
- [ ] Số tiền bằng chữ, PDF view và payload có phản ánh cùng giá trị, cùng currency và cùng trạng thái không?
- [ ] Đã kiểm tra **SAP source → eDocument mapping → payload → provider response** trước khi kết luận nguyên nhân sai lệch chưa?
- [ ] Có phân biệt **DRAFT**, đã ký, đã gửi, đã cấp mã/chấp nhận và bản điều chỉnh/thay thế không?
- [ ] Với giao dịch ngoại tệ: đã kiểm tra đồng tiền, decimal precision, tỷ giá và cơ sở pháp lý của tỷ giá chưa?
- [ ] Có test lỗi/trả về/timeout/retry và bảo đảm không tạo số hóa đơn trùng không?
- [ ] Đã lưu đầy đủ evidence, defect log, retest results và sign-off của nhóm FI/SD/tax/integration chưa?

**Tiêu chí chốt:** Chỉ khi **từng trường được áp dụng, từng phép tính và toàn bộ trạng thái giao dịch đều giải thích được theo baseline, dữ liệu nguồn và pháp luật ở thời điểm phát hành**, mới kết luận quy trình đáp ứng kỳ vọng. Đối với DRAFT-V2 trong bài, kết quả cuối cùng là **FAIL (3 lỗi nguồn; chênh VAT và tổng thanh toán +240.000 VND)**.

## 16. Tài liệu tham khảo và lưu ý triển khai

1. [Cổng Thông tin điện tử Chính phủ — Nghị định 254/2026/NĐ-CP, hiệu lực 01/07/2026](https://chinhphu.vn/?classid=1&docid=218689&pageid=27160&typegroupid=4): khung pháp lý áp dụng cho hóa đơn điện tử trong bối cảnh bài.
2. [Báo điện tử Chính phủ — Hướng dẫn nội dung phải có khi lập hóa đơn điện tử (16/07/2026)](https://xaydungchinhsach.chinhphu.vn/huong-dan-noi-dung-phai-co-khi-lap-hoa-don-dien-tu-119260716103037061.htm): nhóm trường theo Điều 10 và ngoại lệ cần xem xét.
3. [Báo điện tử Chính phủ — Hướng dẫn thể hiện tỷ giá ngoại tệ trên hóa đơn điện tử (17/09/2026)](https://baochinhphu.vn/huong-dan-the-hien-ty-gia-ngoai-te-tren-hoa-don-dien-tu-102260917105012709.htm): nguyên tệ, tỷ giá, Công văn 6810/CT-QLNT.
4. [Cục Thuế — Câu trả lời về tỷ giá thể hiện trên hóa đơn điện tử theo Nghị định 254/2026/NĐ-CP](https://www.gdt.gov.vn/): tra cứu hướng dẫn của cơ quan thuế và văn bản gốc, tránh dùng tỷ giá của SAP làm chuẩn pháp lý khi chưa đối chiếu.
5. [SAP Help — Document and Reporting Compliance, Vietnam](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6ab33fdcdccc4be6bb7ce69e8e87fff4/72b13e31e1d946239f8ecfba85a170be.html): tổng quan khả năng eDocument, theo dõi và yêu cầu giải pháp/phiên bản.
6. [SAP Help Portal](https://help.sap.com/): tra tài liệu đúng SAP S/4HANA edition/release, localization, eDocument và xử lý tax documents.

**Lưu ý:** Mức thuế suất, định dạng XML, ký hiệu hóa đơn, trường bắt buộc, thời điểm ký số, quy trình cấp mã và sửa sai hóa đơn phải được xác nhận với **pháp luật, mẫu đã duyệt và đối tác tích hợp thực tế** ở thời điểm áp dụng. Bảng và JSON demo của bài **chỉ dùng để thực hành đối chiếu**, tuyệt đối không sử dụng thay biểu mẫu điện tử hoặc hồ sơ kê khai hợp lệ.
