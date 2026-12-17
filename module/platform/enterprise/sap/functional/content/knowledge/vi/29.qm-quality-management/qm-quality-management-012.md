# Thực hành tách phần đạt và phần trả nhà cung cấp rồi đối chiếu số lượng với kho và mua hàng

## 1. Bối cảnh: kiểm định đúng nhưng kho và công nợ vẫn có thể sai

Nhà máy nhận một lô **100 vòng** từ nhà cung cấp. Kết quả kiểm định xác định **92 vòng đạt** và **8 vòng không đạt**. Nếu người kiểm tra chỉ nhập kết quả “92 đạt/8 loại” vào SAP QM mà không thực hiện **usage decision (UD)**, **stock posting** và **return to vendor (RTV)** theo quy trình, hệ thống có thể vẫn phản ánh **100 vòng đang ở kho**. Nếu bộ phận kế toán ghi hóa đơn đủ 100 vòng trước khi xử lý hàng trả, công nợ cao hơn phần được chấp nhận.

Bài thuộc chương **Quản lý chất lượng SAP QM** của **SAP_FUNCTIONAL**: cấu hình và kiểm chứng nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Người học phải chứng minh đồng thời:

1. **100 vòng đã nhận** có chứng từ đầu vào liên kết với đúng lô kiểm tra.
2. QM phân loại chính xác **92 đạt, 8 không đạt** và có quyết định xử lý.
3. **92 vòng đạt** được đưa vào loại tồn có thể sử dụng nếu các điều kiện khác cho phép.
4. **8 vòng không đạt** được cách ly rồi trả đúng nhà cung cấp bằng chứng từ thực.
5. Mua hàng và kế toán chỉ ghi nhận **92 × 5.000 = 460.000 đồng** được chấp nhận.
6. Phần còn thiếu được **bên mua chấp thuận đóng**, không tự nhận thêm hàng để làm đẹp PO.

**Tình huống thực hành:** **PRACTICE_CONTEXT_ID=nha-may**, bộ dữ liệu **NM-06**, nhà máy **NM01**, tháng **06/2026**, giờ Việt Nam. Chỉ sử dụng nhánh **phép thử đầu vào độc lập** với lô kiểm tra **IQ-06**. Các nhánh lắp ráp MO-06, sản xuất theo đơn bán, phối trộn, lập lịch và bảo trì được kiểm tra riêng. **Không cộng các vòng IQ-06 vào các lô G-14 hay G-16.** Tình huống bỏ qua thuế; mã định danh dùng cho bài học.

> **Nguyên tắc:** Kết quả kiểm định không thay thế chứng từ kho; phiếu trả hàng chưa post không có nghĩa là hàng đã trả; trạng thái đóng PO không thay thế đối chiếu invoice. Cần kiểm tra **cùng vật tư, plant, PO item, đơn vị tính, lô kiểm tra và thời điểm**.

## 2. Dữ kiện NM-06 và các giả định phải tách bạch

| Dữ kiện nguồn | Giá trị | Ý nghĩa |
|---|---|---|
| Nhà máy | **NM01** | Phạm vi bài kiểm thử |
| Tháng | **06/2026** | Không có ngày/giờ chi tiết của GR, UD hoặc RTV được cho |
| Nhà cung cấp | **NCC-06** | Đối tượng được trả hàng và đối chiếu mua hàng |
| Lô kiểm tra | **IQ-06** | Đầu vào QM cho 100 vòng |
| Đã nhận ban đầu | **100 vòng** | Phải truy chứng từ hàng nhận |
| Đạt kiểm tra | **92 vòng** | Phần được chấp nhận |
| Không đạt | **8 vòng** | Phần không được sử dụng và phải trả |
| Phiếu trả | **RTV-06**, **8 vòng** | Trả **trước khi ghi supplier invoice** |
| Giá chấp nhận | **5.000 đồng/vòng** | Giá trị chấp nhận 92 vòng |
| Supplier invoice | **92 vòng = 460.000 đồng** | Không tính phần 8 đã trả |
| Phần thiếu | **Được bên mua đồng ý đóng** | Không tự đặt mua/nhận bù 8 vòng trong ca |
| Ranh giới | **Không cộng vào G-14, G-16** | Đây là nhánh độc lập với MO-06 |

**Những điều đề bài không xác định:** PO number/item thực tế; số lượng đặt mua ghi trên PO; material code; storage location; batch stock; chính xác ngày GR/RTV/invoice; price control, valuation method, G/L và movement types được cấu hình. Chúng phải được lấy từ hệ thống kiểm thử, không tự gán thành sự thật của NM-06.

Để giải thích logic mua hàng, bài sẽ dùng **một mô hình giả định riêng**: PO item đặt **100 vòng**, không có tồn đầu và không có movement ngoài ca, GR 100 có định giá theo **5.000 đồng/vòng**, không thuế hoặc chênh giá. Khi nói “PO còn 8” hay trình bày bút toán GR/IR, kết luận đó chỉ đúng trong mô hình đã tuyên bố. Nếu PO thực tế đặt lượng khác, phải đối chiếu bằng **PO history**.

**IQ-06 là định danh lô kiểm tra (inspection lot) của ca**, không mặc định là số **batch** quản lý kho. Trong hệ thống có batch management, batch stock là một khóa riêng và phải truy từ chứng từ thực tế.

## 3. Phân biệt năm lớp trạng thái của cùng 100 vòng

| Lớp | Câu hỏi | Trạng thái theo tình huống |
|---|---|---|
| **Goods receipt** | Đã nhận bao nhiêu từ NCC-06? | **100 vòng** ban đầu |
| **Inspection result** | Chấm đạt/không đạt bao nhiêu? | **92 đạt / 8 không đạt** |
| **Usage decision** | Đã có quyết định dùng 92 và xử lý 8 chưa? | Phải có UD/disposition theo policy |
| **Stock posting/RTV** | Hàng đã chuyển loại tồn và 8 có rời kho thật chưa? | Phải chứng minh bằng material document |
| **Purchasing/invoice** | Net receipt, PO completion và invoice đã khớp? | **92** được chấp nhận, trị giá **460.000 đồng** |

Kết quả 92/8 là **phân loại chất lượng của 100 vòng**, không phải 100 + 92 + 8 vòng khác nhau. Khi kiểm định xong mà return chưa post, doanh nghiệp vẫn đang giữ **100 vòng** ở các stock types khác nhau. Khi đã trả 8, doanh nghiệp còn **92 vòng** trong phạm vi ca.

### 3.1. Đường đi dữ liệu giữa các phân hệ

~~~mermaid
flowchart TD
    A["PO từ NCC-06"] --> B["GR 100 vòng tại NM01"]
    B --> C["Inspection lot IQ-06"]
    C --> D["Result recording: 92 đạt, 8 không đạt"]
    D --> E["Usage decision và stock posting"]
    E --> F["92 vòng đạt → stock sử dụng được"]
    E --> G["8 vòng lỗi → giữ ngoài stock khả dụng"]
    G --> H["RTV-06 trả 8 vòng NCC-06"]
    F --> I["Cầu stock và PO history: giữ lại 92"]
    H --> I
    I --> J["Buyer chấp thuận đóng phần thiếu"]
    J --> K["Supplier invoice 92 × 5.000 = 460.000 đồng"]
    K --> L["Đối chiếu QM–MM–Purchasing–FI/AP"]
~~~

Phần **buyer approval** và invoice có thể có workflow khác trong từng triển khai; ràng buộc của ca là **trả 8 trước khi ghi invoice** và **không yêu cầu nhà cung cấp bù thêm phần thiếu**.

## 4. Điều kiện dữ liệu chủ và cấu hình QM trước khi nhận

| Đối tượng | Kiểm tra thực tế | Lỗi thường gặp |
|---|---|---|
| **Material master/QM view** | Inspection setup tại đúng plant, UoM, GR inspection type (ví dụ loại **01** khi được cấu hình) | GR không tạo inspection lot hoặc tạo từ nguồn khác |
| **Inspection plan/characteristics** | Đặc tính kiểm, sampling procedure, method, plan release/validity nếu áp dụng | Không có dữ kiện đáng tin để phân loại 92/8 |
| **Quality info record** | Có hay không theo chính sách supplier QM | Supplier bị khóa vì kiểm soát nguồn cung |
| **BP/supplier purchasing data** | NCC-06 đúng purchasing organization, không bị purchasing block | PO hoặc GR không hợp lệ |
| **Purchase order item** | Material, plant, ordered quantity, UoM, price, GR/IV flags | PO history và giá trị invoice sai scope |
| **Inventory/master** | Storage location, stock type, batch nếu có, valuation class và price control | Không thể chuyển trạng thái hoặc xác định tài khoản |
| **Authorization/workflow** | Người ghi results, người làm UD, MM RTV, buyer chốt PO, FI invoice | Cố vượt quy trình hoặc không ai có quyền phê duyệt |

**Inspection type 01 là ví dụ phổ biến trong nhiều quy trình GR hàng mua, không phải điều kiện cố định của mọi hệ thống SAP.** SAP ECC, SAP S/4HANA hoặc triển khai cloud có ứng dụng/cấu hình khác. Dùng logic của hệ thống thực tế, không tự đặt một t-code hay rule làm chuẩn cho toàn bộ sản phẩm.

Đặc biệt, **material có QM view** không chứng minh GR đã tạo IQ-06; **inspection lot tồn tại** không chứng minh UD đã xong; **UD hoàn tất** không chứng minh RTV 8 đã post.

## 5. Bước 1 — Nhận 100 vòng từ NCC-06

Một đường xử lý SAP thường gặp là **GR cho PO** (ví dụ movement **101**) với lượng **100 vòng** và inspection lot phát sinh theo inspection setup. Trong mô hình bài chọn GR vào **quality inspection stock**. Phải kiểm tra chứng từ thực tế và không khẳng định mọi material đều nhập QI.

**Bằng chứng nhận hàng cần lưu:**

1. PO number/item, supplier **NCC-06**, material/plant **NM01**, ordered quantity thực.
2. Material document **GR 100** với document/year/item, movement type và posting date.
3. Inspection lot **IQ-06**, inspection lot origin và reference đến GR/PO.
4. Stock overview trước/sau GR theo unrestricted, QI, blocked, batch nếu áp dụng.
5. Dấu vết hạch toán GR/FI **nếu có** theo valuation, không tự suy từ QM status.
6. System/client, người post và timestamp để phân biệt các lần chạy test.

Giả sử chưa có hàng của riêng phép thử:

| Mốc | Unrestricted | Quality inspection | Blocked | Returned | On-hand tại doanh nghiệp |
|---|---:|---:|---:|---:|---:|
| Trước GR | 0 | 0 | 0 | 0 | **0** |
| Sau GR 100 vào QI | 0 | **100** | 0 | 0 | **100** |

Ở thời điểm này **chưa thể tuyên bố chỉ còn 92 vòng**. Lượng 92 là kết quả kiểm tra sẽ được ghi tiếp, không tự làm giảm stock 8.

## 6. Bước 2 — Ghi kết quả chất lượng của IQ-06

Kết quả cuối được cho:

~~~text
Số nhận vào kiểm                 = 100 vòng
Số được chấp nhận               =  92 vòng
Số không được chấp nhận         =   8 vòng
Tổng phân loại                  =  92 + 8 = 100 vòng
Chưa phân loại theo ca          =   0 vòng

Tỷ lệ đạt                       = 92 / 100 = 92%
Tỷ lệ không đạt                 =  8 / 100 = 8%
~~~

Các tỷ lệ là **kết quả số học**, không phải ngưỡng chấp nhận mặc định. Trong SAP QM, ghi nhận đặc tính kiểm nghiệm, mẫu đo, defect code và kết quả đánh giá phải theo **inspection plan và quy trình được duyệt**. Nếu dùng lấy mẫu, kích thước mẫu có thể khác **100 vòng nhận**; không tự đồng nhất số mẫu với quantity disposition 92/8.

### 6.1. Khóa cần kiểm tra trước khi lưu results

| Trường | Expected và mục đích |
|---|---|
| Inspection lot | **IQ-06**, không phải lot khác |
| Supplier | **NCC-06** theo PO/GR reference |
| Inspection quantity | **100 vòng**, đúng UoM |
| Accepted/rejected disposition | **92/8**, không đếm một vòng hai lần |
| Defect reason/characteristics | Có kết quả và lý do cho 8 không đạt theo chính sách |
| Inspector và timestamp | Có audit trail và quyền phù hợp |
| Material/plant | Đúng vòng của NM01, không trộn batch/PO khác |

**Không tính 100 vòng IQ-06 vào G-14/G-16.** Hai lô G-14 và G-16 thuộc nhánh cấp vòng cho lệnh **MO-06**, có nguồn và chứng từ riêng. Nếu thực tế cùng material code, phải lọc bằng **PO/item, inspection lot, batch nếu có, stock movements và test scope** để tránh cộng nhầm.

### 6.2. Result recording khác stock posting

Sau khi người kiểm tra bấm lưu kết quả 92/8, nếu hệ thống chưa làm UD/stock posting, bảng stock có thể **vẫn là 100 vòng ở QI**. Không được lấy màn hình “result saved” làm bằng chứng **92 đã unrestricted và 8 đã trả**.

## 7. Bước 3 — Usage decision và tách loại tồn

Sau khi đủ kết quả và thẩm quyền, người phụ trách ra **usage decision (UD)**: **92 vòng đạt** có thể chuyển sang loại tồn sử dụng được; **8 vòng không đạt** phải không còn khả dụng cho sản xuất và được định tuyến trả nhà cung cấp.

Trong nhiều quy trình SAP, **stock posting 92 từ quality inspection sang unrestricted** có thể liên quan movement **321** khi phù hợp. Phần 8 lỗi có thể được **return trực tiếp từ QI** hoặc **cách ly ở blocked stock trước khi xuất trả**, tùy thiết kế. Không chạy cả hai luồng cho cùng 8 vòng.

### 7.1. Hai đường xử lý khác nhau

| Đường | Trước RTV-06 | Sau RTV-06 | Điều kiện kiểm chứng |
|---|---|---|---|
| **A – trả trực tiếp** | 92 được release; 8 còn trong stock type cho phép trả trực tiếp | 8 được post trả, giữ lại 92 | Return từ QI/nguồn hợp lệ, đủ PO và inspection reference |
| **B – cách ly rồi trả** | 92 unrestricted; 8 blocked/segregated | Blocked giảm 8 khi return, giữ 92 | Có stock transfer phù hợp trước return và không post thừa |

**Minh họa đường B** nếu tất cả chứng từ đã post đúng:

| Mốc | Unrestricted | QI | Blocked | Returned tích lũy | On-hand |
|---|---:|---:|---:|---:|---:|
| Sau GR | 0 | **100** | 0 | 0 | **100** |
| Sau UD, trước RTV | **92** | 0 | **8** | 0 | **100** |
| Sau RTV | **92** | 0 | 0 | **8** | **92** |

Nếu hệ thống trả 8 trực tiếp từ QI, **không phát sinh blocked 8** như bảng này; kết quả cuối vẫn **92 giữ lại và 8 trả**. Không xem **blocked 8** đồng thời là **returned 8** khi goods movement chưa post.

### 7.2. Kiểm soát trước khi cấp cho sản xuất

Những vòng **không đạt** không được tự chuyển vào unrestricted hay xuất sử dụng để làm số tồn khớp. Cần xem **stock type**, status của inspection lot, quyết định QM, batch status (nếu có) và chứng từ thực. Nếu đơn vị có quy trình chấp nhận ngoại lệ hoặc tái kiểm, đó là **một quyết định nghiệp vụ khác có phê duyệt**, không được ngầm áp vào 8 vòng đã xác định trả ở NM-06.

## 8. Bước 4 — Trả 8 vòng theo RTV-06

**RTV-06** phải được chứng minh bằng **return/goods movement đã post**, đúng **8 vòng**, đúng nhà cung cấp **NCC-06** và PO/GR reference. Một yêu cầu trả hoặc phiếu in chưa post không làm giảm tồn kho.

Trong SAP MM, một số quy trình **return delivery theo GR/PO** dùng movement **122**, còn **returns PO** có thể dùng **161**. Cần chọn **một đường được hệ thống hỗ trợ**; không post đồng thời cả 122 và 161 cho cùng 8 vòng. Nguồn stock để trả có thể khác theo UD/stock posting và cấu hình.

| Thuộc tính RTV | Điều phải đối chiếu |
|---|---|
| Supplier | **NCC-06** |
| Inspection lot | **IQ-06**, quantity bị từ chối **8** |
| PO reference | PO item của 100 vòng nhận trong bài |
| Material, plant, stock type | Đúng lô vật tư của NM01, đúng nơi xuất |
| Quantity/UoM | **8 vòng**, cùng đơn vị với GR |
| Actual posted document | Material/returns document ID, fiscal year/item, movement, posting date |
| Hạch toán nếu có | Giá trị return theo valuation/account determination thực tế |
| Proof | Goods movement và stock trước/sau; không chỉ return request |

### 8.1. Cầu số lượng sau khi return

~~~text
GR đã nhận                     = +100 vòng
RTV-06 đã post                 =   −8 vòng
Lượng giữ lại ròng             =  +92 vòng
QM accepted                    =   92 vòng
QM rejected và returned        =    8 vòng
~~~

**Nếu return chưa post:** on-hand vẫn **100 vòng**, dù kết quả QM đã ghi **92 đạt/8 loại**. **Nếu return bị đảo:** phải xét cả reversal và không xem 8 vẫn còn ở nhà cung cấp chỉ vì phiếu RTV cũ có trong lịch sử.

**Nếu return bị post hai lần:** 100 − 8 − 8 = **84**, sai với kết quả chấp nhận 92. Vì vậy phải kiểm tra actual material documents và business reference, không chỉ nhìn mã phiếu “RTV-06” do người dùng nhập.

## 9. Bước 5 — Đóng phần thiếu của đơn mua theo phê duyệt

Trong tình huống nguồn, **bên mua đồng ý đóng phần còn thiếu**. Điều đó có nghĩa là không yêu cầu NCC-06 bù thêm phần đã trả chỉ để đưa tổng nhận ròng lên một giá trị mong muốn. Quyết định đóng thiếu phải xuất hiện trong **PO item/status, hồ sơ chấp thuận và báo cáo công việc mua hàng**, không chỉ là một câu trao đổi miệng.

### 9.1. Khi giả sử PO ordered quantity = 100

| PO measure | Quantity | Giải thích |
|---|---:|---|
| Ordered | **100** | Giả định minh họa PO item đặt 100 |
| Goods receipt | **+100** | GR ban đầu |
| Return | **−8** | RTV-06 đã post |
| Net received/retained | **92** | 100 − 8 |
| Chênh so lượng đặt | **8** | Lượng không tiếp tục nhận theo buyer approval |

**Không mặc định mọi PO history sẽ hiển thị “open 8” theo cùng cách**; ứng dụng tính remaining/open quantities còn xét **delivery tolerance, final delivery flag, reference/return flow và rule của report**. Kiểm tra từng dòng PO history, không chỉ số tổng GR.

Nếu PO thực tế **không đặt 100**, tuyệt đối không dùng bảng giả định để kết luận lượng còn mở. Bài chỉ cung cấp chắc chắn **100 vòng đã nhận**, **8 trả** và **chấp nhận 92**; ordered quantity phải được đọc từ PO trong hệ thống test.

### 9.2. Cách xử lý closure

1. Xác minh **RTV-06 đã post**, không còn yêu cầu NCC-06 bù 8 theo quyết định đã duyệt.
2. Lưu **buyer approval** và lý do chấp nhận giao thiếu sau kiểm tra chất lượng.
3. Cập nhật **delivery completed/final delivery indicator** hoặc quy trình đóng item tương đương theo cấu hình, quyền và workflow thực tế.
4. Kiểm tra **open PO, MRP, procurement follow-up và GR/IR** sau closure; không để tác vụ tự động yêu cầu nhận bổ sung 8 trái chính sách.
5. Chuyển hồ sơ invoice cho FI/AP kèm PO, inspection lot, RTV và lượng chấp nhận.

**Phân biệt trạng thái:**

| Trạng thái | Mục đích | Điều không được suy ra |
|---|---|---|
| **QM usage decision** | Ra quyết định chất lượng của IQ-06 | Không tự đóng PO hoặc ghi hóa đơn |
| **RTV posted** | Trừ 8 vòng khỏi tồn và phản ánh trả NCC | Không tự thay buyer approval |
| **Final delivery/completion** | Không dự kiến nhận thêm theo quyết định mua hàng | Không chứng minh GR/IR hoặc invoice đã khớp |
| **Final invoice indicator** | Điều khiển kỳ vọng invoice theo quy trình | Không tự bật chỉ vì RTV đã xảy ra; phải xét invoice và chính sách |

**Không xóa sửa PO history** để làm biến mất GR 100 và RTV −8. Chính cặp chứng từ này là bằng chứng tại sao số lượng chấp nhận cuối chỉ 92.

## 10. Bước 6 — Hóa đơn NCC-06 chỉ cho 92 vòng được chấp nhận

### 10.1. Phép tính giá trị

~~~text
Giá mỗi vòng                            =   5.000 đồng
Giá trị 100 vòng nhận ban đầu           = 500.000 đồng
Số vòng trả theo RTV-06                 =       8 vòng
Giá trị 8 vòng trả                      =  40.000 đồng
Số lượng chấp nhận để tính hóa đơn      =      92 vòng
Giá trị supplier invoice hợp lệ         = 460.000 đồng

Đối chiếu: 500.000 − 40.000             = 460.000 đồng
~~~

Vì **8 vòng đã được trả trước khi lập supplier invoice**, đường nghiệp vụ được yêu cầu là **invoice 92 vòng, 460.000 đồng**. Không tự thay bằng mô hình “ghi invoice 100 rồi mới làm credit memo” trong khi bộ dữ liệu cho biết trình tự khác. Nếu hệ thống thật có invoice trước return, cần thiết kế một case khác và các chứng từ điều chỉnh riêng.

### 10.2. Đối chiếu trước khi post invoice

| Khóa | Kỳ vọng trong ca |
|---|---|
| Supplier | **NCC-06** |
| PO item | Cùng PO của GR 100/RTV 8 |
| Invoice quantity | **92 vòng** |
| Invoice net value | **460.000 đồng** |
| Tax | **Không tính trong ca** |
| Goods receipt/return references | Có đủ dấu vết để chứng minh net receipt **92** |
| Document status | Phải xác minh **đã post** trước khi coi AP phát sinh |
| Duplicate detection | Không tạo thêm invoice cho đúng một nghĩa vụ 92 vòng |

Hệ thống có thể sử dụng **PO-based** hoặc **GR-based invoice verification** theo item và cấu hình. Cần xem giá trị thực trong PO và invoice verification, không mặc định mọi PO đều cài GR-based IV. Nếu MIRO hoặc ứng dụng invoice đề xuất **100 vòng** từ GR ban đầu, người xử lý phải truy **RTV-06/PO history** và áp dụng cơ chế chọn lượng được phép; không ký duyệt 100 chỉ vì màn hình gợi ý.

Một invoice **parked** không đồng nghĩa AP đã được post. Một invoice **posted nhưng payment blocked** vẫn có thể phát sinh công nợ. Không nhập nhằng **nhận hóa đơn, hạch toán và thanh toán**.

### 10.3. Vì sao không sửa sai bằng journal FI tùy ý?

Nếu kho vẫn giữ 100 nhưng kế toán chỉ ghi 460.000, vấn đề **stock và GR/IR** chưa được chứng minh đã xử lý đúng. Ngược lại, nếu RTV 8 đã post nhưng invoice 100, AP đang phản ánh nhiều hơn **40.000 đồng** so với phần chấp nhận trong ca. Đừng tạo journal G/L 40.000 để “cân” một tổng khi supplier invoice và kho vẫn sai nguồn.

Phải sửa bằng **chứng từ đúng loại**, cân nhắc reversal/correction được duyệt, đúng posting period và liên kết PO/invoice; bảo toàn audit trail.

## 11. Cầu FI/GRIR giả định cho hàng nhận, hàng trả và hóa đơn

Để thấy rõ ý nghĩa hạch toán, xét **mô hình đơn giản được tuyên bố rõ**: PO 100 vòng, GR 100 có định giá **5.000 đồng/vòng**, không thuế, không chênh giá, không ngoại tệ hoặc movement khác, tài khoản **GR/IR (WRX)** theo cách hạch toán thông thường.

| Bước | Nợ (đồng) | Có (đồng) | Ý nghĩa kế toán trong mô hình |
|---|---:|---:|---|
| **GR 100** | Inventory **500.000** | GR/IR **500.000** | Hàng nhận và nghĩa vụ GR/IR tạm thời |
| **RTV 8** | GR/IR **40.000** | Inventory **40.000** | Giảm tồn và đối ứng phần trả |
| **Invoice 92** | GR/IR **460.000** | AP NCC-06 **460.000** | Chỉ ghi phần hàng được chấp nhận |

**Bảng này minh họa chiều Nợ/Có kinh tế, không cam kết mọi SAP system sẽ tạo đúng ba chứng từ FI như vậy.** Trong thực tế có thể có khác biệt từ **valuation method, price control, transaction/account keys, blocked stock, non-valuated GR, split valuation, currency, price differences, invoice blocking hoặc return process**. Phải truy chứng từ thực và account determination.

### 11.1. Kiểm tra số cuối trong mô hình

~~~text
Inventory net                   = 500.000 − 40.000 = 460.000 đồng
AP posted cho NCC-06            = 460.000 đồng

GR/IR (WRX):
  Credit GR                      = 500.000
  Debit RTV                      =  40.000
  Debit Invoice                  = 460.000
  Net GR/IR balance              = 500.000 − 40.000 − 460.000
                                 = 0 đồng
~~~

Phép kiểm **net WRX = 0** chỉ là kỳ vọng của mô hình **không chênh giá/tax/FX**. Khi có nhiều PO items, tổng WRX của cả plant bằng 0 **không chứng minh** không còn chênh ở từng item; cần so **PO/item, reference, value và dấu Nợ/Có**.

### 11.2. Bridge quantity và bridge value là hai phép kiểm khác nhau

| Đối chiếu | Công thức/câu hỏi | Kết quả ca |
|---|---|---|
| **QM quantity** | Accepted + Rejected = Received? | 92 + 8 = **100** |
| **Warehouse on-hand** | GR − Posted RTV − consumption khác = stock còn? | 100 − 8 = **92** |
| **Purchasing net receipt** | GR và RTV trên cùng PO item? | **92** theo giả định |
| **Invoice quantity** | Lượng được NCC tính tiền = accepted? | **92** |
| **Invoice value** | Quantity × unit price? | 92 × 5.000 = **460.000** |
| **FI/valuation** | Stock value, WRX và AP phù hợp theo thiết kế? | **460.000 / 0 / 460.000** trong mô hình |

Nếu material có standard price khác **5.000 đồng**, số **stock value** có thể không bằng invoice net **460.000** và phát sinh chênh vào tài khoản khác; khi ấy **không tự kết luận lỗi vì ba tổng trên không bằng nhau**. Phải lập bridge theo cấu hình thực tế.

## 12. Ma trận kiểm soát tại từng mốc của IQ-06

| Mốc nghiệp vụ | Kết quả QM | Goods movement trong ca | Total on-hand | Net PO receipt khi PO=100 | Supplier invoice/AP |
|---|---|---|---:|---:|---:|
| Trước GR | Chưa có kết quả | Chưa có | **0** | **0** | **0 đồng** |
| Sau GR | Chưa ra UD | GR **+100** | **100** | **100** | **0** |
| Sau UD, trước RTV | **92 đạt / 8 không đạt** | Có thể chỉ đổi stock type | **100** | **100 trước return** | **0** |
| Sau RTV-06 | **92/8** | GR +100, RTV −8 | **92** | **92** | **0**, chưa invoice |
| Sau invoice | **92/8** | Không có thêm stock movement vì invoice | **92** | **92**, buyer đã duyệt đóng thiếu | **460.000 đồng** |

**Đừng cộng một inspection lot status với một movement cùng lúc.** Con số **92 đạt** thể hiện phân loại; con số **8 returned** là biến động kho của phần 8 bị loại. Cùng tám vòng có thể từng đi qua QI rồi blocked, nhưng **không được tính đồng thời như hai lô hàng khác nhau**.

### 12.1. Các invariant cần giữ sau hoàn tất

~~~text
Received 100 = Accepted 92 + Rejected 8
Posted GR +100 − Posted RTV 8 = Net retained 92
Usable 92 + QI 0 + Blocked 0 = On-hand 92
Supplier returned quantity = 8
Invoice quantity = 92
Invoice value = 460.000 đồng
Additional receipt required after buyer-approved closure = 0
~~~

Với dữ liệu thực có opening stock hoặc các chứng từ khác, cần **lọc đúng phạm vi của IQ-06**. Không yêu cầu tồn tổng toàn plant bằng 92 khi có hàng của đơn mua khác. Đồng thời **không cộng IQ-06 vào các lô G-14 hoặc G-16** trong phép thử độc lập này.

### 12.2. Truy từ kết quả QM đến nhà cung cấp

~~~text
IQ-06 (inspection lot 100)
  ├─ Result recording / UD: 92 accepted, 8 rejected
  ├─ GR material document +100 → PO/item → NCC-06
  ├─ Stock posting 92 usable; 8 segregated (nếu có)
  └─ RTV-06 material document −8 → PO/item → NCC-06
         └─ Buyer-approved PO completion
                └─ Supplier invoice 92 / 460.000
                       └─ FI/AP & GR/IR reconciliation
~~~

Nếu một mắt xích thiếu **PO/item**, **material document ID** hoặc **inspection lot reference**, phải điều tra trước khi tuyên bố “đã khép kín”. Chỉ thấy NCC-06 trên invoice không đủ để chứng minh hàng được trả đúng lô IQ-06.

## 13. Quy trình kiểm tra trên SAP theo vai trò

Những transaction/app sau chỉ là ví dụ quen thuộc ở hệ thống SAP GUI phù hợp; một số hệ thống S/4HANA Cloud sẽ sử dụng ứng dụng Fiori hoặc workflow khác. Người học phải xác minh **release, quyền và chức năng đang triển khai**.

### Bước 1 — MM Purchasing: xác minh nguồn

Trong **ME23N** hoặc ứng dụng Purchase Order display:

- Truy supplier **NCC-06**, PO number/item, ordered quantity thực, material, plant, UoM, giá và flags.
- Kiểm tra **PO history** ở đúng item; ghi số GR, return và invoice nếu đã có.
- Nếu dùng giả định PO 100, xác nhận mức **net 92 sau return** và quyết định đóng lượng còn thiếu **8**.
- Không sửa quantity nguồn để biến GR + RTV thành một GR 92 giả mạo.

### Bước 2 — MM Inventory: xác minh GR và số tồn

Trong **MIGO/Post Goods Movement** và stock overview như **MMBE**:

- Tìm **material document GR 100** với PO reference.
- Kiểm tra **đúng stock type** sau GR, plant NM01 và batch nếu có.
- Chụp số liệu tại **trước/sau** từng goods movement.
- Không khẳng định 100 vòng “đã trả 8” trước khi có material document return.

### Bước 3 — SAP QM: xác minh lot, result và UD

Trong **QA32/QA33**, **QE51N**, **QA11** hoặc các ứng dụng tương đương:

- Tìm inspection lot **IQ-06** và reference đến GR/PO.
- Kiểm tra **inspection quantity 100**, kết quả **92/8**, inspector và thời gian.
- Xem **usage decision code**, quyền duyệt và stock postings.
- Kiểm tra quantity đi vào **unrestricted** và quantity được **cách ly/return** bằng material documents.

Không coi lô được đánh dấu “completed” là bằng chứng stock **đã tự chuyển**, nếu UD còn thiếu stock posting hoặc return.

### Bước 4 — MM/QM: kiểm tra RTV-06

- Xác định **return process** thực tế (ví dụ 122 dựa vào original GR hoặc returns PO).
- Xem **RTV-06** tương ứng với **8 vòng** và **NCC-06**; ghi actual material/returns document, posting date, movement type.
- Kiểm tra **stock after RTV = 92** trong ca, 8 không còn nằm ở QI/blocked trong doanh nghiệp.
- Kiểm tra **return không bị duplicate hoặc reversed**.

### Bước 5 — Buyer: đóng phần thiếu

- Lấy **approval của bên mua** cho việc không nhận hàng thay thế.
- Kiểm tra final delivery/completion theo quy trình, ảnh hưởng đến open PO và MRP.
- Không tự gắn final invoice indicator khi chưa kiểm tra invoice state và chính sách.

### Bước 6 — AP/FI: kiểm tra invoice và GR/IR

- Trong **MIRO/Create Supplier Invoice**, kiểm tra **92 × 5.000 = 460.000 đồng**, không thuế theo ca.
- Xác minh invoice **đã post** nếu kết luận AP tăng; ghi document ID.
- Truy FI accounting document, AP và **WRX/GRIR** nếu được dùng; so PO item, amount, signs và posting period.
- Nếu invoice **500.000 đồng**, điều tra invoice/PO/return trước khi lập sửa/hủy hợp lệ.

### Bước 7 — Ký nghiệm thu

Lưu **PO, GR, IQ-06 results/UD, stock movement(s), RTV-06, buyer approval, invoice, AP/GRIR bridge** cùng system/client, time zone, kỳ, owner và ảnh/log. Bản chụp tổng stock **92** một mình không chứng minh **8 đã được trả đúng NCC-06**.

## 14. Ma trận chẩn đoán sai lệch QM–MM–Purchasing–FI

| Hiện tượng | Nguyên nhân có thể | Cách kiểm chứng và xử lý |
|---|---|---|
| GR 100 nhưng không thấy IQ-06 | QM view/inspection setup, plant hoặc GR origin không đúng | Xem material master và GR document; không tự tạo lot khác để che |
| Inspection lot không đủ 100 | GR thiếu, UoM conversion, lot split hoặc sai PO | So GR/lot/PO references và số lượng |
| Kết quả 92/8 nhưng QI stock vẫn 100 | Chưa UD hoặc stock posting chưa thành công | Kiểm tra UD status và material documents |
| 8 rejected vẫn unrestricted | Quy tắc disposition hoặc transfer sai | Xem stock type, batch status, GI và quyền |
| RTV-06 được tạo nhưng on-hand vẫn 100 | Return chưa post hoặc bị đảo | Xem actual return material doc và posting status |
| On-hand chỉ còn 84 | Return 8 bị post hai lần hoặc có GI khác | Reconcile movements theo document, reversal chain |
| PO còn mở yêu cầu 8 | Chưa buyer closure hoặc báo cáo open khác logic | Xem approval, completion flag, purchasing follow-up |
| Invoice vẫn ghi 500.000 | Chọn quantity 100 hoặc bỏ qua RTV | So invoice 100 với quantity accepted 92 |
| AP 460.000 nhưng WRX còn dư | GR/RTV/IV có difference, item khác hoặc valuation issue | Bridge theo PO item, account/currency và cutoff |
| Tồn 92 đạt nhưng chưa được dùng | Chưa release khỏi QI, bị blocked/batch status hoặc thiếu quyền | So stock types, UD và stock posting |
| Hóa đơn đã nhập nhưng AP không đổi | Document parked/blocked before posting | Kiểm tra document status thực tế |
| IQ-06 xuất hiện trong báo cáo MO-06/G-14/G-16 | Trộn dataset hoặc reference/batch không đúng | Lọc PO, lot, material, documents và scope |
| Return sai supplier | Reference của PO/return hoặc BP selection sai | Truy NCC-06 ở PO, GR, RTV và invoice |
| RTV không xuất được từ QI | Return procedure không hỗ trợ source stock đó | Xem quy tắc QM–IM và đường blocked→RTV được duyệt |
| User không làm được UD | Quyền, workflow, lot status hoặc thiếu kết quả | Role/authorization trace, inspection characteristics |

**Chẩn đoán theo điểm đứt đầu tiên:** GR → inspection result → UD/stock posting → RTV → PO closure → invoice/FI. Nếu lỗi gốc là **stock movement chưa post**, không sửa bằng **G/L journal**; nếu lỗi invoice, không tạo thêm stock adjustment tùy ý.

## 15. Bộ test dương, âm và kiểm tra chạy lại

| Case ID | Hành động hoặc biến thể | Expected result |
|---|---|---|
| **QM-P01** | Nhận **100 vòng NCC-06** đúng PO/plant | GR 100, lot IQ-06 có reference |
| **QM-P02** | Ghi results **92 đạt/8 không đạt** | Tổng phân loại 100, có người kiểm/defect evidence |
| **QM-P03** | UD và stock posting | 92 usable, 8 còn ở tuyến return/cách ly |
| **QM-P04** | Post **RTV-06 8 vòng** | Stock còn 92; return đúng NCC-06 |
| **QM-P05** | Buyer ký chấp nhận đóng thiếu | Open PO được xử lý theo rule, không tự đặt bù 8 |
| **QM-P06** | Invoice sau RTV | 92 vòng × 5.000 = 460.000 đồng; AP/GRIR được đối chiếu |
| **QM-N01** | Invoice **100 vòng** dù chỉ chấp nhận 92 | Không đạt tiêu chí; phải phát hiện chênh **40.000 đồng** |
| **QM-N02** | Chỉ ghi result rejected 8, chưa post RTV | On-hand vẫn **100**; không kết luận stock 92 |
| **QM-N03** | Thử xuất 8 rejected cho production | Bị kiểm soát theo stock type/quality policy |
| **QM-N04** | Gửi lại RTV-06 sau khi 8 đã post | Không được làm giảm stock thêm 8; phát hiện duplicate |
| **QM-N05** | Đóng PO trước approval | Không đạt workflow/policy |
| **QM-N06** | Cộng IQ-06 vào G-14/G-16 | Bị loại khỏi phạm vi báo cáo ca |
| **QM-R01** | Reconcile lặp cùng nguồn/cutoff | Kết quả vẫn GR 100, RTV 8, stock 92, invoice 460.000 |

**Test âm PASS khi kiểm soát được yêu cầu hoạt động đúng**. Trong một hệ thống thực tế, giao diện có thể báo error, tạo blocked document hoặc yêu cầu approval thay vì chỉ hiển thị một popup. Không khẳng định một thông báo chuẩn duy nhất cho mọi triển khai.

### 15.1. Phép thử không nhân đôi return

~~~text
Trước retry: 1 RTV-06 đã post 8 → stock 92.
Retry hợp lệ: không phát sinh thêm stock movement 8 → stock vẫn 92.
Sai: 2 return movements × 8 → stock 100 − 16 = 84.
~~~

Kiểm tra **business reference, message/correlation ID nếu qua interface, actual material document IDs và trạng thái commit**. Không khẳng định một mã tùy chọn “RTV-06” tự động bảo đảm chống trùng; phải có cơ chế được dự án triển khai và bằng chứng no-duplicate.

## 16. Bài thực hành NM-06: từ lô kiểm tra đến công nợ NCC-06

### Đề bài

Nhà máy **NM01** trong **06/2026** nhận **100 vòng từ NCC-06** vào lô kiểm tra **IQ-06**. Kết quả cuối: **92 đạt, 8 không đạt**. Nhóm chất lượng chấp thuận sử dụng phần đạt; **8 vòng được trả theo RTV-06 trước khi ghi hóa đơn**. Bên mua đồng ý **đóng phần còn thiếu**, không nhận bù. Giá **5.000 đồng/vòng**, không thuế, không giao dịch khác trong phạm vi phép thử.

Để thực hành PO history, **giả định PO đặt 100**, GR 100 vào **quality inspection stock**. Sau UD, **92 sang unrestricted** và **8 cách ly ở blocked**; rồi xuất trả đúng 8 từ blocked qua quy trình được cấu hình. Đây là đường stock mẫu, không cố định mọi hệ thống phải xử lý như vậy. Không cộng các lượng trong case vào **G-14/G-16**.

**Yêu cầu:**

1. Lập bảng **unrestricted, QI, blocked, returned, on-hand** ở bốn mốc: sau GR; sau UD trước RTV; sau RTV; sau invoice.
2. Tính **tỷ lệ đạt/không đạt, net received, giá trị return, giá trị chấp nhận và supplier invoice**.
3. Với PO giả định đặt 100, giải thích **chênh 8** giữa ordered và net receipt, và việc buyer-approved closure tác động đến kế hoạch nhận tiếp ra sao.
4. Nếu result recording đã có **92/8** nhưng chưa post RTV, kho có thể chỉ còn **92 vòng** không? Vì sao?
5. Nếu invoice ghi đủ **100 × 5.000**, chênh giá trị với nghĩa vụ được chấp nhận là bao nhiêu? Truy những chứng từ nào trước khi sửa?
6. Một interface gửi lại **RTV-06** khi return 8 đã được post. Cần kiểm tra gì để không trừ hàng hai lần?
7. Nêu tối thiểu **tám bằng chứng** từ QM, kho, purchasing và FI/AP giúp chứng minh 8 vòng đã trả đúng NCC-06 và không trộn vào G-14/G-16.

<details>
<summary><strong>Đáp án tự đối chiếu — nha-may / IQ-06</strong></summary>

**1.** Trong đường minh họa:

| Mốc | Unrestricted | QI | Blocked | Returned | On-hand |
|---|---:|---:|---:|---:|---:|
| Sau GR | 0 | **100** | 0 | 0 | **100** |
| Sau UD, trước RTV | **92** | 0 | **8** | 0 | **100** |
| Sau RTV | **92** | 0 | 0 | **8** | **92** |
| Sau invoice | **92** | 0 | 0 | **8** | **92** |

**2.** Tỷ lệ đạt **92%**, không đạt **8%**. Giữ ròng **92 vòng**; trả **8 vòng** giá **40.000 đồng**. Giá trị 100 vòng ban đầu **500.000**, phần được chấp nhận **92 × 5.000 = 460.000 đồng**; hóa đơn **460.000 đồng** trong ca.

**3.** PO ordered **100** theo giả định; net received **100−8=92**, chênh **8 vòng**. Bên mua phải ghi nhận chấp thuận không nhận tiếp, cập nhật trạng thái completion/final delivery theo hệ thống và xác minh báo cáo PO/MRP không tự yêu cầu bù 8.

**4.** **Không thể kết luận chỉ từ kết quả QM.** Nếu RTV chưa post và không có các movement khác, tổng stock tại doanh nghiệp vẫn **100**, dù có thể phân loại **92 usable/8 blocked** sau UD. Chỉ return goods movement thực mới giảm tổng on-hand xuống 92.

**5.** Invoice 100 = **500.000 đồng**, cao hơn phần được chấp nhận **40.000 đồng**. Truy **PO/GR 100, result/UD 92/8, RTV-06, stock by type, supplier invoice status và GR/IR/FI**, sau đó sửa qua chứng từ hợp lệ chứ không tạo G/L journal bù.

**6.** Kiểm tra source/business reference, actual RTV material document/year/item, interface message ID và trạng thái commit/ack; nếu 8 đã post thì retry không được tạo thêm một movement −8. Kết quả vẫn **1 return 8, stock 92**, không phải 84.

**7.** Ví dụ: PO number/item + NCC-06; material/plant/UoM; GR material document 100; inspection lot **IQ-06** gắn GR; result **92/8** và inspector; UD code; material documents chuyển stock; RTV-06 actual return document **8**; stock overview trước/sau; buyer approval/final delivery status; invoice **92/460.000** và FI/AP/WRX; filter/source references xác nhận IQ-06 tách khỏi **G-14/G-16**.

</details>

## 17. Checklist nghiệm thu và bàn giao

- [ ] Đã cố định **PRACTICE_CONTEXT_ID=nha-may**, nhánh IQ-06 độc lập, plant **NM01**, supplier **NCC-06**, kỳ **06/2026**, đơn vị vòng và đồng, không thuế.
- [ ] Inspection lot **IQ-06** có GR/PO reference, quantity nhận **100** và material/plant đúng.
- [ ] Result recording và usage decision phân loại **92 đạt + 8 không đạt = 100**, có người duyệt và evidence.
- [ ] 92 được chuyển vào stock **thực sự có thể sử dụng**, 8 loại bị giữ ngoài unrestricted rồi trả.
- [ ] **RTV-06** đã post **8 vòng trước hóa đơn**, đúng NCC-06, không bị reverse/duplicate.
- [ ] Sau RTV, lượng giữ lại **92**, không còn 8 vòng lỗi treo sai trong QI/blocked theo luồng đã chọn.
- [ ] Với giả định PO ordered 100, net receipt **92**, buyer-approved closure xử lý phần thiếu **8**; không tạo GR bù khi chưa có hàng.
- [ ] Supplier invoice đã post cho **92 × 5.000 = 460.000 đồng** theo dữ kiện, không ghi 100 vòng hoặc 500.000 đồng.
- [ ] Khi mô hình kế toán đơn giản áp dụng, Inventory net **460.000**, AP **460.000**, WRX net **0**; nếu khác cấu hình thì có cầu giải thích FI riêng.
- [ ] Có đối chiếu theo **PO item, GR/RTV material docs, inspection lot, stock type, invoice/FI**, không chỉ nhìn total stock hoặc tổng WRX.
- [ ] **Không cộng dữ liệu IQ-06 vào G-14/G-16 hoặc MO-06** vì đây là phép thử độc lập.
- [ ] Negative tests đã xét invoice 100, chưa post return, duplicate RTV, không cho dùng hàng lỗi và buyer approval trước PO closure.
- [ ] Hồ sơ có **actual document IDs, posting dates, source references, run/test IDs, owner, approvals và sign-off**.

**Kết luận nghiệp vụ:** Tách phần đạt và phần trả nhà cung cấp trong SAP QM không dừng ở tỷ lệ kiểm định. Ở **IQ-06**, nhà máy nhận **100 vòng**, chấp nhận **92** và trả **8 theo RTV-06 trước invoice**, sau đó bên mua đồng ý đóng phần thiếu. Lượng giữ lại phải là **92 vòng** và giá trị invoice đúng **460.000 đồng**. Chỉ nghiệm thu khi chứng minh **UD, stock posting, RTV, PO history, buyer approval và FI/GRIR** phù hợp, không trả trùng và **không trộn IQ-06 với các lô G-14/G-16** của một nhánh sản xuất khác.
