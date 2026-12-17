# Gắn dữ liệu đầu vào, đầu ra và báo cáo cho từng bước trong thiết kế quy trình đích ERP

## 1. Vì sao phải thiết kế dữ liệu theo từng bước của quy trình đích?

Trong dự án **ERP_IMPLEMENTATION**, thiết kế quy trình đích (*to-be process design*) không chỉ là vẽ sơ đồ hoạt động hoặc chỉ định phòng ban nào thực hiện một tác vụ. ERP cần làm cho dữ liệu di chuyển chính xác qua các bước mua hàng, bán hàng, kho, kế toán và những hệ thống liên quan. Mỗi bước phải biết **nhận dữ liệu nào, kiểm tra gì, tạo hoặc cập nhật dữ liệu gì, chuyển cho ai và được theo dõi bằng báo cáo nào**.

Ví dụ, bộ phận Mua hàng có thể thông báo “đã phát hành đơn mua”, nhưng Kho không biết nhận hàng theo phiên bản đơn nào; Kế toán có hóa đơn nhưng không khớp được dòng nhận hàng; báo cáo công nợ không phản ánh đúng khoản phải trả. Vấn đề không nằm ở thiếu nút chức năng, mà ở **hợp đồng dữ liệu và điểm bàn giao chưa được thiết kế xuyên suốt**.

Bài học thuộc chương **Thiết kế quy trình đích** tập trung vào việc chuyển một quy trình nghiệp vụ thành tập các bước **có dữ liệu, người sở hữu, kiểm soát, đầu ra và thông tin quản trị rõ ràng**. Đây là cơ sở cho lựa chọn/cấu hình ERP, khảo sát chênh lệch (*fit-gap*), phát triển tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử liên phòng ban, nghiệm thu, cutover và hỗ trợ vận hành.

Sau bài học, người học có thể:

1. Thiết kế bảng đặc tả bước với input, output, kiểm soát, điểm giao và báo cáo.
2. Xác định nguồn dữ liệu chuẩn, khóa liên kết, trạng thái và mức chi tiết (*grain*) của dữ liệu.
3. Tách **đầu ra nghiệp vụ**, **sự kiện tích hợp**, **bằng chứng kiểm soát** và **báo cáo** để không nhầm lẫn.
4. Thiết lập quy tắc đối soát và xử lý ngoại lệ khi các phòng ban nhận dữ liệu không khớp.
5. Chuyển thiết kế thành cấu hình, mapping, test case SIT/UAT, báo cáo vận hành và tài liệu bàn giao.

**Nguyên tắc cốt lõi:** Một bước chỉ được coi là bàn giao thành công khi đầu ra của bước đó **đủ điều kiện để bước tiếp theo sử dụng**, có thể xác minh bằng dữ liệu và trạng thái, không chỉ vì người thao tác đã nhấn “Lưu” hoặc API đã phản hồi.

## 2. Phân biệt dữ liệu đầu vào, đầu ra, trạng thái và báo cáo

| Thành phần | Câu hỏi cần trả lời | Ví dụ ở bước nhận hàng |
| --- | --- | --- |
| **Đầu vào (input)** | Bước cần dữ liệu nào, từ đâu, phiên bản nào, điều kiện gì? | Đơn mua được duyệt, dòng hàng, lượng còn chờ nhận, mã nhà cung cấp, đơn vị tính |
| **Xử lý và kiểm soát** | Ai thực hiện, hệ thống xác minh điều gì, điểm phê duyệt nào? | Kiểm tra mã hàng, lượng nhận, kho đích, quyền nhận và mức chênh lệch cho phép |
| **Đầu ra (output)** | Dữ liệu/chứng từ/trạng thái nào được tạo hoặc cập nhật? | Phiếu nhận hàng, số lượng đã nhận, tồn kho, trạng thái đơn mua |
| **Bên nhận (consumer)** | Bước nào dùng đầu ra, cần trường gì để tiếp tục? | Kế toán phải trả dùng dòng nhận hàng để đối chiếu với hóa đơn |
| **Báo cáo (report/view)** | Ai cần quan sát kết quả và ngoại lệ, ở thời điểm nào? | Báo cáo hàng nhận chưa có hóa đơn, chênh lệch PO–nhận hàng |
| **Bằng chứng kiểm soát** | Có thể chứng minh bước đã xử lý đúng thế nào? | ID phiếu, người xác nhận, dấu thời gian, log chỉnh sửa, kết quả đối soát |

Một **đầu ra** có thể là chứng từ được tạo, thuộc tính được cập nhật hoặc sự kiện nghiệp vụ được công bố. Một **báo cáo** là cách đọc và tổng hợp dữ liệu để quản trị hoặc đối soát, không nhất thiết là dữ liệu mới do bước đó sinh ra. Ví dụ, phiếu nhận hàng là đầu ra giao dịch; “hàng nhận chưa có hóa đơn” là báo cáo kết hợp nhiều đầu ra của các bước.

### 2.1. Phân biệt dữ liệu chủ, giao dịch, tham chiếu và phân tích

- **Dữ liệu chủ (master data):** Khách hàng, nhà cung cấp, hàng hóa, đơn vị tính, tài khoản, kho, pháp nhân. Dữ liệu phải có owner và quy tắc hiệu lực.
- **Dữ liệu giao dịch (transactional data):** Đề nghị mua, đơn mua, phiếu nhận, hóa đơn, khoản thanh toán, bút toán.
- **Dữ liệu tham chiếu/cấu hình:** Loại chứng từ, mã thuế, ma trận quyền, điều kiện thanh toán, trạng thái, lý do trả hàng.
- **Dữ liệu dẫn xuất/tổng hợp:** Số còn nhận, số chưa lập hóa đơn, tuổi nợ, chỉ số tiến độ, dashboard.
- **Sự kiện/log:** Ai thay đổi trạng thái, thời điểm nào, thông điệp đã gửi/nhận và kết quả xử lý.

Không tạo nhiều bản dữ liệu chủ độc lập chỉ để phục vụ từng bước nếu điều đó làm phát sinh mâu thuẫn. Cần xác định **nguồn dữ liệu có thẩm quyền** theo từng đối tượng và quy tắc đồng bộ, nhưng vẫn tôn trọng đặc thù của ứng dụng liên quan.

## 3. Xác định ranh giới quy trình trước khi chi tiết hóa

Trước khi gắn dữ liệu, nhóm triển khai xác nhận:

1. **Điểm bắt đầu:** Sự kiện nào tạo một hồ sơ quy trình? Ví dụ nhu cầu mua đã được ghi nhận.
2. **Điểm kết thúc:** Điều gì chứng minh quy trình hoàn tất trong phạm vi go-live? Ví dụ hàng đã nhận, hóa đơn được đối chiếu và khoản thanh toán được ghi nhận.
3. **Đơn vị giao dịch:** Một hồ sơ/đơn mua, một dòng đơn, một lần nhận hay một bút toán? Mỗi cấp có thể có trạng thái khác nhau.
4. **Biến thể:** Pháp nhân, kho, loại hàng, loại đơn, nhà cung cấp, loại thanh toán và quy tắc kiểm soát.
5. **Hệ thống:** ERP, phần mềm kho (WMS), cổng nhà cung cấp, ngân hàng, hệ thống hóa đơn hay ứng dụng hiện hữu.
6. **Điều kiện nằm ngoài phạm vi:** Bước do hệ thống khác thực hiện vẫn cần owner và điểm bàn giao nếu ảnh hưởng quy trình.

**Ví dụ:** Quy trình Procure-to-Pay (P2P) có thể bắt đầu ở đề nghị mua và kết thúc ở thanh toán được ghi nhận/đối soát. Nếu doanh nghiệp chỉ triển khai ERP đến bước hạch toán phải trả trong giai đoạn một, phải nêu rõ thanh toán do hệ thống nào thực hiện, dữ liệu trả về thế nào và chỉ số tổng thể được theo dõi bởi ai.

### 3.1. Không vẽ sơ đồ bằng tên module

Một sơ đồ chỉ ghi “Purchasing → Inventory → Finance” không đủ để thiết kế. Cần mô tả **sự kiện nghiệp vụ** và **kết quả phải trao đổi**:

~~~mermaid
flowchart TD
    A["Đề nghị mua đủ dữ liệu"] --> B["Duyệt theo hạn mức"]
    B --> C["Đơn mua được phát hành"]
    C --> D["Xác nhận nhận hàng"]
    D --> E["Đối chiếu hóa đơn với PO và nhận hàng"]
    E --> F["Ghi nhận công nợ"]
    F --> G["Thanh toán và đối soát"]
    D --> H["Báo cáo nhận hàng và tồn kho"]
    E --> I["Báo cáo chênh lệch đối chiếu"]
    G --> J["Báo cáo công nợ và thanh toán"]
~~~

Các báo cáo trong sơ đồ thường **đọc dữ liệu từ nhiều bước**, không phải mỗi bước bắt buộc xuất một file mới. Sơ đồ chỉ là mẫu giảng dạy; doanh nghiệp phải xác định điều kiện ghi sổ, nhận hàng và thanh toán theo quy trình/pháp nhân thực tế.

## 4. Hồ sơ chuẩn cho một bước quy trình đích

Mỗi bước quan trọng nên có **step contract** (đặc tả đầu vào–xử lý–đầu ra–bàn giao), liên kết với bản đồ quy trình.

| Trường | Nội dung cần xác định |
| --- | --- |
| **Step ID và phiên bản** | Ví dụ P2P-04 v1.0, không dùng riêng tên “Nhận hàng” |
| **Mục tiêu** | Kết quả nghiệp vụ của bước và điều kiện hoàn thành |
| **Trigger** | Sự kiện/trạng thái/điều kiện nào cho phép bắt đầu |
| **Vai trò và thẩm quyền** | Ai thực hiện, ai phê duyệt, ai chịu trách nhiệm dữ liệu và ai nhận bàn giao |
| **Input và nguồn** | Trường bắt buộc, định dạng, trạng thái, hệ thống nguồn chuẩn, ID tham chiếu |
| **Quy tắc xác minh** | Kiểm tra giá trị, quyền, trùng, số lượng, tỷ giá, mã thuế, chính sách ngoại lệ |
| **Xử lý** | Tạo/sửa/đọc dữ liệu gì, chuyển đổi nào, công thức nào |
| **Output và trạng thái** | Chứng từ, dữ liệu mới/cập nhật, mã ID, phiên bản, sự kiện đầu ra |
| **Consumer và handoff** | Ai sử dụng, điều kiện nhận thành công, hạn xử lý và cách từ chối |
| **Report/alert** | Báo cáo vận hành, kiểm soát, đối soát hoặc cảnh báo mà bước cung cấp dữ liệu |
| **Bằng chứng** | Nhật ký, số chứng từ, kết quả kiểm thử, dấu thời gian, biên bản và người ký |
| **Ngoại lệ** | Thiếu dữ liệu, sai mã, giao dịch trùng, hủy/đảo, sửa sau duyệt, timeout |
| **Yêu cầu chất lượng** | Tần suất, độ trễ cho phép, tải giờ cao điểm, bảo mật, khả năng khôi phục |
| **Truy vết** | Requirement ID, fit-gap ID, cấu hình, interface ID, báo cáo ID và test case |

Mỗi hồ sơ cần chỉ rõ **thời điểm dữ liệu có hiệu lực**: sau khi người dùng lưu nháp, sau phê duyệt, sau ghi sổ, hay sau khi bên nhận xác nhận. Đây là thông tin quyết định việc bước sau được phép xử lý hay không.

### 4.1. Mẫu ngắn có thể đưa vào phụ lục thiết kế

~~~yaml
step_id: P2P-04
step_name: Xac nhan nhan hang
trigger: PO da duoc phe duyet va con so luong cho nhan
input:
  - po_id
  - po_line_id
  - item_id
  - ordered_qty
  - remaining_qty
  - uom
  - warehouse_id
validation:
  - ma_hang_va_don_vi_tinh_hop_le
  - nguoi_nhan_co_quyen_tai_kho
  - luong_nhan_nam_trong_quy_tac_da_duyet
output:
  - goods_receipt_id
  - receipt_line_id
  - received_qty
  - received_at
  - receipt_status
consumer: Accounts_Payable
report_ids:
  - RPT-P2P-02
  - RPT-P2P-03
exception_owner: Truong_kho
~~~

Đây là **ví dụ cấu trúc mô tả**, không phải schema API hay cấu hình ERP chạy trực tiếp. Phần tiếng Việt, tên trường và quy tắc phải được chuẩn hóa theo tài liệu thiết kế thực tế và người sở hữu nghiệp vụ.

## 5. Ma trận đầu vào, đầu ra và báo cáo cho luồng P2P

Giả sử doanh nghiệp triển khai luồng **đề nghị mua → duyệt → đơn mua → nhận hàng → nhận/đối chiếu hóa đơn → ghi công nợ → thanh toán**. Bảng sau là thiết kế tham khảo theo nghiệp vụ phổ biến, không mặc định mọi ERP hoặc địa phương có cùng chính sách.

| Step ID / bước | Đầu vào chính | Đầu ra và trạng thái | Báo cáo/kiểm soát liên quan |
| --- | --- | --- | --- |
| **P2P-01: Lập đề nghị mua** | Đơn vị yêu cầu, mã hàng, lượng, ngày cần, ngân sách tham chiếu | PR ID, dòng PR, trạng thái nháp/đã gửi | Danh sách PR thiếu dữ liệu, nhu cầu theo bộ phận |
| **P2P-02: Phê duyệt** | PR đã gửi, hạn mức, vai trò, ngân sách và chứng cứ | PR được duyệt/từ chối/trả lại, log phê duyệt | PR chờ duyệt quá hạn, ngoại lệ quyền và ngân sách |
| **P2P-03: Phát hành PO** | PR hợp lệ, nhà cung cấp, giá, điều kiện giao, địa chỉ/kho | PO ID và dòng PO, trạng thái phát hành, lượng chờ nhận | PO đang mở, cam kết mua, chậm giao, chênh giá |
| **P2P-04: Nhận hàng** | PO đã phát hành, mã hàng, lượng còn nhận, kho, kết quả kiểm tra chất lượng nếu áp dụng | Goods receipt (GR) ID, dòng nhận, tồn kho/trạng thái nhận | Nhận hàng theo PO, nhận thiếu/thừa, hàng nhận chưa hóa đơn |
| **P2P-05: Nhận và đối chiếu hóa đơn** | Hóa đơn nhà cung cấp, PO, GR, thuế/giá theo chính sách | Kết quả đối chiếu đạt/chờ xử lý, sai lệch có mã | Danh sách hóa đơn lệch lượng/giá/thuế, hóa đơn bị giữ |
| **P2P-06: Ghi nhận phải trả** | Hóa đơn đã đủ điều kiện, mapping tài khoản, số liệu thuế và đối soát | AP document ID, bút toán, công nợ mở, ngày đến hạn | Sổ công nợ phải trả, tuổi nợ, đối soát phân hệ–sổ cái |
| **P2P-07: Thanh toán và khớp** | Khoản phải trả đã duyệt, tài khoản ngân hàng, điều kiện thanh toán | Payment ID, trạng thái ngân hàng, khoản phải trả đã giảm/đóng | Danh sách thanh toán, giao dịch chưa khớp, công nợ còn mở |

**Chú ý:** Một PO có thể có nhiều lần nhận hàng; một lần nhận hàng có thể gắn nhiều dòng; hóa đơn và thanh toán có thể theo nhiều đợt. Thiết kế dữ liệu không được giả định quan hệ **một PO = một GR = một hóa đơn = một khoản thanh toán** khi quy trình thực tế cho phép quan hệ một–nhiều hoặc nhiều–nhiều.

### 5.1. Bốn câu hỏi cần hỏi ở mỗi điểm bàn giao

1. **Bên gửi đã hoàn tất nghiệp vụ nào?** Ví dụ PO ở trạng thái phát hành hợp lệ chứ không phải nháp.
2. **Bên nhận cần dữ liệu tối thiểu nào?** Kho cần dòng hàng và lượng còn nhận; Kế toán cần tham chiếu PO/GR để đối chiếu.
3. **Khi dữ liệu không đạt, ai xử lý?** Thiếu mã, lượng vượt ngưỡng, sai giá, hóa đơn trùng có owner khác nhau.
4. **Làm sao biết đã nhận thành công?** Có trạng thái, log, ID tương quan và báo cáo đối soát, không chỉ một lần gửi thông điệp.

## 6. Ví dụ số liệu xuyên suốt: một PO nhận hàng hai đợt

### 6.1. Giả định của bài học

Một doanh nghiệp phân phối có pháp nhân **VN01** mua một mặt hàng theo đơn mua **PO-1008**:

| Dữ kiện | Giá trị giả định |
| --- | ---: |
| PO ID / dòng | PO-1008 / 10 |
| Mã hàng | SKU-A |
| Số lượng đặt | 100 chiếc |
| Đơn giá trước thuế | 500.000 VND/chiếc |
| Tổng giá trị PO trước thuế | 50.000.000 VND |
| Đợt nhận thứ nhất | GR-001: 60 chiếc |
| Đợt nhận thứ hai | GR-002: 40 chiếc |
| Hóa đơn đợt thứ nhất | INV-S01: 60 chiếc theo đơn giá PO |
| Hóa đơn đợt thứ hai | INV-S02: 40 chiếc theo đơn giá PO |
| Thuế, chiết khấu, phí, tỷ giá | **Ngoài phạm vi phép tính minh họa**; thực tế phải thiết kế riêng theo chính sách áp dụng |

**Giá trị PO:**

\[
100\times500.000 = 50.000.000\ \text{VND}
\]

Sau GR-001, lượng đã nhận = **60**, lượng còn nhận = **40**, giá trị hàng đã nhận theo giá PO = **30.000.000 VND**. Sau GR-002, lượng đã nhận lũy kế = **100**, lượng còn nhận = **0**, giá trị đã nhận = **50.000.000 VND**.

| Thời điểm | Đã đặt | Đã nhận lũy kế | Còn nhận | Giá trị nhận lũy kế, trước thuế |
| --- | ---: | ---: | ---: | ---: |
| Sau phát hành PO | 100 | 0 | 100 | 0 VND |
| Sau GR-001 | 100 | 60 | 40 | 30.000.000 VND |
| Sau GR-002 | 100 | 100 | 0 | 50.000.000 VND |

### 6.2. Kết nối sang hóa đơn và công nợ

Kế toán nhận INV-S01 cho **60 chiếc × 500.000 = 30.000.000 VND** trước thuế, tham chiếu dòng PO-1008/10 và GR-001. Khi đúng quy tắc đối chiếu đã phê duyệt, hóa đơn đợt thứ nhất được ghi nhận công nợ phải trả **30.000.000 VND** trong mô hình đơn giản này. INV-S02 tương ứng **40 chiếc × 500.000 = 20.000.000 VND** trước thuế, tham chiếu GR-002.

Nếu chưa thanh toán:

\[
\text{AP chưa thanh toán, trước các yếu tố ngoài ví dụ} = 30.000.000+20.000.000 = 50.000.000\ \text{VND}
\]

Nếu thanh toán đợt một **30.000.000 VND** và sau đó thanh toán đợt hai **20.000.000 VND**, số dư công nợ của **hai hóa đơn giả định này** lần lượt từ **50.000.000 → 20.000.000 → 0 VND**. Khi vận hành thực, không tự dùng các con số trước thuế làm số thanh toán nếu hóa đơn còn thuế, phí, giữ lại hay khoản điều chỉnh.

### 6.3. Truy vết các ID qua bước

| Đầu ra | Khóa chính | Khóa tham chiếu cần giữ | Consumer |
| --- | --- | --- | --- |
| Đơn mua | PO-1008 / dòng 10 | PR ID/dòng và mã nhà cung cấp khi có | Kho, Kế toán, báo cáo mua hàng |
| Nhận hàng đợt 1 | GR-001 / dòng 10 | PO-1008 / dòng 10 | Tồn kho, Kế toán phải trả |
| Nhận hàng đợt 2 | GR-002 / dòng 10 | PO-1008 / dòng 10 | Tồn kho, Kế toán phải trả |
| Hóa đơn đợt 1 | INV-S01 / dòng 10 | PO-1008/10 và GR-001/10 | AP, sổ cái, báo cáo thanh toán |
| Hóa đơn đợt 2 | INV-S02 / dòng 10 | PO-1008/10 và GR-002/10 | AP, sổ cái, báo cáo thanh toán |
| Thanh toán | Payment ID từng đợt | AP document ID và tham chiếu ngân hàng | Sổ công nợ, đối soát ngân hàng |

**Kết luận dữ liệu:** Báo cáo “còn nhận” phải dựa trên **lượng PO trừ lượng nhận hợp lệ** theo quy tắc trạng thái; báo cáo “còn phải trả” phải dựa trên **hóa đơn/công nợ và khoản thanh toán đã ghi nhận**, không tính đơn giản từ lượng PO chưa nhận. Hai báo cáo đo hai giai đoạn khác nhau.

## 7. Thiết kế từ điển dữ liệu và quy tắc ánh xạ

Sơ đồ quy trình chỉ có ích khi từng thông tin chuyển giữa các bước được định nghĩa thống nhất. Dùng **data dictionary** và **mapping specification** để mô tả:

| Trường | Kiểu/đơn vị | Ý nghĩa và quy tắc | Nguồn chuẩn | Bên sử dụng |
| --- | --- | --- | --- | --- |
| **po_id** | Chuỗi | ID đơn mua duy nhất trong phạm vi đã chốt | ERP Purchasing | Kho, AP, báo cáo |
| **po_line_id** | Chuỗi/số | ID dòng mua, không suy từ thứ tự hiển thị | ERP Purchasing | GR, hóa đơn, đối soát |
| **item_id** | Chuỗi | Mã hàng chuẩn, còn hiệu lực với pháp nhân | Master data đã được phê duyệt | Mua hàng, Kho, Kế toán |
| **ordered_qty** | Số thập phân, theo UOM | Lượng đặt của dòng PO tại phiên bản hợp lệ | ERP Purchasing | Kho, báo cáo PO |
| **received_qty** | Số thập phân, theo UOM | Lượng được chấp nhận ở một dòng GR | ERP/WMS theo phân quyền nguồn | Tồn kho, AP |
| **invoiced_qty** | Số thập phân, theo UOM | Lượng được ghi nhận trên dòng hóa đơn | AP/Invoice | Báo cáo đối chiếu |
| **unit_price** | Số tiền/đơn vị | Giá và đồng tiền theo điều kiện mua đã duyệt | PO và chính sách giá | AP, báo cáo mua |
| **currency_code** | Mã đồng tiền | Đồng tiền giao dịch; không lẫn đồng tiền ghi sổ | PO/đối tượng giao dịch | AP, báo cáo |
| **document_status** | Mã trạng thái | Trạng thái nghiệp vụ có ý nghĩa đã xác nhận | Hệ thống sở hữu chứng từ | Bước sau, báo cáo |
| **updated_at** | Thời gian có múi giờ/quy tắc chuẩn | Thời điểm cập nhật phục vụ đồng bộ và audit | Hệ thống ghi sự kiện | IT, điều tra lỗi |

**Tên trường trong bảng là ví dụ khái niệm**, không mặc định các sản phẩm ERP có cùng schema. Khi thực hiện, bổ sung độ dài, kiểu số và độ chính xác, giá trị null, bảng mã, thuộc tính bảo mật, ngày hiệu lực và ví dụ hợp lệ/không hợp lệ.

### 7.1. Mapping cần ghi cả chuyển đổi dữ liệu

Nếu WMS dùng đơn vị “thùng” còn ERP mua theo “chiếc”, mapping phải ghi **quy tắc quy đổi được duyệt**, thời điểm áp dụng, cách làm tròn, xử lý sản phẩm không có hệ số và kiểm tra lượng thực tế. Không ghép hai trường có tên tương tự rồi cho rằng có cùng ý nghĩa.

Nếu hệ thống bán hàng dùng mã khách nội bộ khác ERP, phải có **bảng ánh xạ mã**, owner duyệt, phiên bản, trạng thái hiệu lực và cách báo lỗi khi không tìm thấy mã. Không âm thầm tạo mã mới hoặc tự gán khách mặc định khi kiểm soát không cho phép.

### 7.2. Dữ liệu gốc và dữ liệu dẫn xuất

Ví dụ **remaining_qty = ordered_qty – accepted_received_qty**, nhưng công thức đầy đủ có thể phải xét hủy dòng, trả hàng, điều chỉnh, lượng đang vận chuyển và trạng thái kiểm tra chất lượng. Vì vậy, data owner phải chốt **sự kiện nào làm tăng hoặc giảm lượng**, không chỉ định nghĩa một phép trừ.

Khi số liệu trong nhiều bảng không khớp, quyết định **nguồn chuẩn theo từng đối tượng và thời điểm**. Ví dụ PO là nguồn cho lượng đặt, GR đã xác nhận là nguồn cho lượng nhận, AP là nguồn cho công nợ đã ghi nhận, còn sổ cái là nguồn đối soát số dư theo chính sách kế toán.

## 8. Đầu vào của một bước phải có hợp đồng chất lượng

Với từng input, nên đặt tiêu chí kiểm tra trước khi bước xử lý:

| Kiểm tra | Câu hỏi thực hiện | Cách xử lý khi không đạt |
| --- | --- | --- |
| **Completeness** | Thiếu ID, pháp nhân, mã hàng, lượng, địa điểm hay trường bắt buộc? | Chặn, đưa hàng đợi lỗi hoặc yêu cầu bổ sung theo quy tắc |
| **Validity** | Kiểu dữ liệu, mã chuẩn, kỳ/ngày hiệu lực, phạm vi quyền có hợp lệ? | Ghi mã lỗi rõ và owner dữ liệu |
| **Consistency** | Đơn vị tính, đồng tiền, trạng thái và số lượng có nhất quán giữa hai hệ thống? | Điều tra mapping, không tự ghi số sai |
| **Uniqueness** | Cùng chứng từ/sự kiện đã xử lý trước đó chưa? | Kiểm tra định danh và idempotency |
| **Timeliness** | Dữ liệu đến đủ sớm để bước sau đạt thời hạn? | Theo dõi độ trễ, backlog, cảnh báo |
| **Authorization** | Người hoặc tài khoản dịch vụ có quyền tạo/sửa/duyệt? | Từ chối và lưu dấu vết theo thiết kế |
| **Reconciliation** | Số lượng, giá trị hoặc trạng thái có khớp nguồn chuẩn? | Giữ xử lý ngoại lệ tới khi được giải quyết/phê duyệt |

**Đầu vào chưa đạt không được biến thành dữ liệu hợp lệ chỉ vì bước phía sau cần chạy tiếp.** Phải có cơ chế sửa hoặc xử lý ngoại lệ được chủ thể có thẩm quyền duyệt; tránh cấp quyền rộng hoặc sửa dữ liệu trực tiếp ngoài quy trình để vượt chặn UAT.

## 9. Thiết kế báo cáo cho từng bước: báo cáo dùng để ra quyết định gì?

Báo cáo không nên xuất phát từ câu hỏi “ERP có sẵn bao nhiêu report?” mà từ **người nhận cần kiểm soát điều gì và bằng chứng lấy từ dữ liệu bước nào**.

### 9.1. Bốn nhóm báo cáo quan trọng

| Nhóm | Mục đích | Ví dụ liên quan P2P |
| --- | --- | --- |
| **Vận hành** | Hướng dẫn người dùng xử lý việc đang chờ | PR chờ duyệt, PO chưa giao, hàng chờ kiểm tra |
| **Ngoại lệ/cảnh báo** | Phát hiện sai dữ liệu, quá hạn, mâu thuẫn hoặc xử lý thất bại | GR vượt lượng cho phép, hóa đơn không khớp PO/GR, tích hợp lỗi |
| **Đối soát/kiểm soát** | Chứng minh số và trạng thái giữa bước/hệ thống khớp | Nhận hàng chưa lập hóa đơn, AP phân hệ so với sổ cái, chi trả so với ngân hàng |
| **Quản trị/KPI** | Theo dõi hiệu quả cả quy trình và xu hướng | Thời gian từ PR đến PO, tỷ lệ đối chiếu đạt lần đầu, tuổi công nợ |

Mỗi báo cáo cần **report ID, owner, đối tượng sử dụng, định nghĩa chỉ số, mức chi tiết, nguồn, thời điểm dữ liệu, tần suất cập nhật, quyền truy cập và tiêu chí đối soát**. Nếu cần file in/xuất, bổ sung mẫu, trường hiển thị và cách bảo vệ dữ liệu.

### 9.2. Báo cáo nào xuất phát từ bước nào?

| Report ID | Tên/đối tượng | Dữ liệu đầu vào báo cáo | Grain và bộ lọc | Điều kiện kiểm chứng |
| --- | --- | --- | --- | --- |
| **RPT-P2P-01** | PR chờ duyệt | PR và lịch sử luồng duyệt | PR ID; đơn vị, người duyệt, tuổi chờ | Không lấy PR đã duyệt/đã hủy vào tập chờ |
| **RPT-P2P-02** | PO còn chờ nhận | Dòng PO và GR hợp lệ | PO ID + dòng; kho, nhà cung cấp, ngày hẹn | Lượng đặt, đã nhận và còn nhận khớp quy tắc |
| **RPT-P2P-03** | Hàng nhận chưa có hóa đơn | GR và các dòng invoice đã đối chiếu | GR line và quan hệ invoice; ngày nhận, nhà cung cấp | Không đếm trùng khi một GR liên kết nhiều invoice |
| **RPT-P2P-04** | Hóa đơn bị giữ vì sai lệch | Hóa đơn, PO, GR, mã lỗi đối chiếu | Invoice line; loại lỗi, owner, tuổi tồn | Chỉ gồm trạng thái bị giữ theo thiết kế |
| **RPT-P2P-05** | Tuổi nợ phải trả | AP, hạn thanh toán, bút toán điều chỉnh, thanh toán | Vendor/AP doc; kỳ, pháp nhân, đồng tiền | Tổng khớp công nợ và sổ theo cùng thời điểm |
| **RPT-P2P-06** | Thanh toán chưa đối soát | Payment và phản hồi giao dịch ngân hàng | Payment/transaction ID; ngày, trạng thái | Không coi đã gửi lệnh là đã thanh toán thành công |

**Grain là cực kỳ quan trọng:** Nếu báo cáo RPT-P2P-03 nối một GR dòng 60 chiếc với hai dòng hóa đơn, một phép join không đúng khóa có thể nhân đôi lượng nhận. Báo cáo phải xác định mối quan hệ nhiều–nhiều và phương pháp cộng gộp trước khi triển khai SQL/BI.

### 9.3. Mẫu định nghĩa một báo cáo

**RPT-P2P-03 — Hàng nhận chưa có hóa đơn (minh họa)**

- **Câu hỏi nghiệp vụ:** Những dòng hàng đã được chấp nhận nhận nhưng chưa được ghi nhận hóa đơn đầy đủ theo quy tắc đối chiếu?
- **Owner:** Trưởng AP phối hợp Kho; chủ dữ liệu xác nhận định nghĩa.
- **Nguồn:** Dòng GR đã xác nhận và dòng invoice đủ điều kiện theo chính sách; liên kết bằng tham chiếu GR/PO line.
- **Mức chi tiết:** Pháp nhân + GR line + PO line + mã hàng + đơn vị tính; giữ tham chiếu hóa đơn để kiểm chứng.
- **Chỉ số:** Lượng nhận hợp lệ trừ lượng đã được invoice/match theo cùng đơn vị và phạm vi; giá trị tham khảo theo quy tắc định giá đã phê duyệt.
- **Thời điểm:** Chốt tại thời điểm báo cáo theo múi giờ được định nghĩa; có độ trễ cập nhật nếu tích hợp batch.
- **Bộ lọc:** Nhà cung cấp, kho, pháp nhân, tuổi tồn, mã hàng, trạng thái.
- **Ngoại lệ:** Trả hàng, credit note, hủy GR, hóa đơn chưa ghi nhận, nhiều hóa đơn cho một GR; phải có quy tắc riêng.
- **Kiểm chứng:** Đối chiếu từng dòng của tập dữ liệu thử với chứng từ nguồn, sau đó đối chiếu tổng với nguồn chuẩn đã phê duyệt.

Các tên và cách xác định ở đây là ví dụ. **Không lấy giá trị “hàng nhận chưa hóa đơn” từ phép trừ đơn giản nếu quy trình có hoàn trả, giữ chất lượng hoặc đối chiếu nhiều bước.**

## 10. Đầu ra và báo cáo phải truy vết được: data lineage

*Data lineage* cho biết số liệu đi từ nguồn nào, qua biến đổi nào, vào bảng/trạng thái nào rồi đến báo cáo hoặc bút toán nào. Nó đặc biệt quan trọng khi người dùng hỏi “vì sao tổng trên báo cáo khác tổng ở màn hình đơn?”.

Ví dụ đường đi cho lượng đã nhận:

~~~mermaid
flowchart LR
    A["PO line: ordered_qty"] --> B["Kiểm tra lượng còn nhận"]
    C["WMS/ERP: GR accepted_qty"] --> D["Chuẩn hóa UOM và trạng thái"]
    D --> E["Ledger nhận hàng/tồn kho theo thiết kế"]
    B --> F["Tính lượng còn nhận"]
    D --> F
    F --> G["RPT-P2P-02: PO còn nhận"]
    D --> H["RPT-P2P-03: GR chưa invoice"]
    I["Invoice line được match"] --> H
~~~

Với từng trường hoặc KPI quan trọng, nên có **đường dẫn nguồn → mapping/biến đổi → dữ liệu đích → báo cáo**, kèm thời điểm hiệu lực và owner. Việc này hỗ trợ xử lý lỗi, diễn tập migration và kiểm toán kết quả nghiệm thu.

### 10.1. Ba kiểu đối chiếu

1. **Đối chiếu bản ghi:** Có bao nhiêu giao dịch nguồn gửi, đích nhận hợp lệ, lỗi hoặc chờ? ID nào thiếu/trùng?
2. **Đối chiếu số lượng/giá trị:** Lượng nhận, lượng invoice, số tiền AP/GL có khớp theo quy tắc không?
3. **Đối chiếu trạng thái:** ERP ghi “đã phát hành” nhưng WMS vẫn chưa nhận, hoặc payment “đã gửi” nhưng ngân hàng “từ chối”?

Mỗi kiểu đối chiếu cần mẫu số, thời điểm, ngưỡng sai lệch, owner xác nhận, cách điều tra và cách đóng ngoại lệ. **Chênh lệch được phê duyệt** phải có căn cứ và người có quyền chấp nhận, không xóa log hoặc làm báo cáo loại sai lệch để có số khớp giả.

## 11. Thiết kế trạng thái và xử lý ngoại lệ

Một bước có thể tạo **nhiều trạng thái** thay vì chỉ “thành công/thất bại”. Ví dụ một phiếu nhận hàng:

| Trạng thái minh họa | Ý nghĩa | Có được chuyển cho AP chưa? |
| --- | --- | --- |
| Draft | Đang nhập, có thể sửa theo quyền | Không, nếu quy trình yêu cầu xác nhận trước |
| Submitted | Đã gửi kiểm tra/chấp nhận | Theo chính sách; thường chưa dùng như GR cuối |
| Accepted/Posted | Đã được xác nhận hợp lệ và có hiệu lực theo thiết kế | Có, nếu đáp ứng tất cả điều kiện đối chiếu |
| Rejected | Bị từ chối vì lỗi hoặc không đạt chất lượng | Không; phải xử lý ngoại lệ |
| Reversed/Cancelled | Đã đảo/hủy theo quy trình có dấu vết | Tác động báo cáo và AP theo quy tắc điều chỉnh |

Trạng thái và quy tắc có thể khác giữa các sản phẩm ERP. **Không dùng một nhãn “Completed” chung cho tất cả** nếu Completed ở hệ thống nguồn chỉ là gửi thành công, còn ở hệ thống đích là xử lý nghiệp vụ hoàn tất.

### 11.1. Một số ngoại lệ cần có luồng riêng

- **Nhận hàng từng phần:** PO chưa đóng, báo cáo còn nhận phải chính xác theo từng dòng.
- **Nhận quá hoặc thiếu:** So với ngưỡng đã phê duyệt, có quyền duyệt ngoại lệ, không âm thầm tăng lượng PO.
- **Hóa đơn trước khi hàng về:** Phải có chính sách xử lý, giữ hoặc ghi nhận phù hợp, không tự áp đặt một mô hình trên mọi doanh nghiệp.
- **Hóa đơn trùng:** Định nghĩa khóa nhận diện trùng theo nhà cung cấp, số hóa đơn, pháp nhân và phạm vi áp dụng; có quy trình kiểm tra.
- **Hủy/đảo GR hoặc invoice:** Lưu lịch sử, cập nhật báo cáo đúng kỳ, có quy tắc xử lý khi giao dịch đã ghi sổ.
- **Sai mã/UOM/đồng tiền:** Dừng hoặc chuyển hàng đợi lỗi, owner sửa, chạy lại có kiểm soát và đối soát.
- **Timeout khi tích hợp:** Kiểm tra hệ thống đích trước khi phát lại, tránh nhân đôi chứng từ.

### 11.2. Handoff contract phải bao gồm lỗi

Một hợp đồng bàn giao giữa P2P-04 và P2P-05 cần mô tả: **GR nào đủ điều kiện**, khóa tham chiếu, trường bắt buộc, deadline, người nhận, cách báo lỗi thiếu PO line, thời gian xử lý ngoại lệ, owner chịu trách nhiệm và trạng thái để kiểm chứng. Nếu thiếu bất kỳ trường khóa nào, cần cơ chế loại và xử lý, không suy đoán từ tên hàng hoặc số tiền.

## 12. Phân vai sở hữu dữ liệu, bước và báo cáo

**E2E process owner** chịu trách nhiệm cho kết quả xuyên suốt, nhưng không nhất thiết là người phê duyệt mọi dữ liệu hay cấu hình. Cần tách trách nhiệm:

| Vai trò | Trách nhiệm trọng tâm |
| --- | --- |
| **E2E process owner** | Chốt ranh giới, điểm bàn giao, KPI và ngoại lệ xuyên phòng ban trong phạm vi được ủy quyền |
| **Step/functional owner** | Xác nhận đầu vào, quy tắc và đầu ra của bước nghiệp vụ |
| **Master/data owner** | Định nghĩa dữ liệu chuẩn, chất lượng, mapping, quyền và quy tắc hiệu lực |
| **Report owner** | Định nghĩa chỉ số, thời điểm, bộ lọc, grain, tiêu chí đúng và người sử dụng |
| **IT/application/integration owner** | Cách lưu/truyền dữ liệu, phân quyền kỹ thuật, log, SLA và khả năng khôi phục |
| **Finance/control owner** | Xác nhận bút toán, quyền phê duyệt, quy tắc kiểm soát và đối soát theo thẩm quyền |
| **Đối tác ERP** | Phân tích, cấu hình, phát triển, tích hợp, tài liệu và test theo phạm vi đã cam kết |
| **PM/PMO** | Điều phối quyết định, phụ thuộc, rủi ro, tiến độ và thay đổi phạm vi |

### 12.1. RACI minh họa cho báo cáo GR chưa hóa đơn

| Công việc | E2E owner | Kho | Kế toán AP | IT/Đối tác |
| --- | --- | --- | --- | --- |
| Chốt mục đích báo cáo và điểm bàn giao | **A** | C | **R** | C |
| Xác nhận lượng nhận có hiệu lực | C | **A/R** | C | C |
| Chốt logic đã lập hóa đơn, kỳ và đối soát | C | C | **A/R** | C |
| Xây dữ liệu, mapping và báo cáo | C | C | C | **A/R** theo SOW |
| UAT số liệu và giải thích ngoại lệ | C | **R** (GR) | **A/R** (AP/report) | C |

RACI chỉ có ý nghĩa khi **A có quyền ra quyết định cho kết quả cụ thể**. Nếu một doanh nghiệp phân quyền duyệt báo cáo khác, phải cập nhật đúng cơ chế quản trị, không sao chép máy móc bảng minh họa.

## 13. Đầu ra dữ liệu khi có tích hợp ngoài ERP

Trong thực tế, nhiều bước to-be có thể diễn ra ở WMS, hệ thống bán hàng, ngân hàng hoặc dịch vụ hóa đơn. Khi đó cần xác định cả **business event** và **technical message**:

| Thuộc tính | Ý nghĩa cần chốt |
| --- | --- |
| Business key | PO/GR/invoice/payment ID nào xác định giao dịch nghiệp vụ |
| Event ID / correlation ID | Cách nhận diện một lần thay đổi hoặc ghép các log xuyên hệ thống |
| Source of truth | Hệ thống nào có quyền quyết định dữ liệu/trạng thái cuối |
| Payload và mapping | Các trường nguồn/đích, đơn vị, đồng tiền, mã đối chiếu, ngày giờ |
| Trigger và thời điểm | Sự kiện nào gửi, real-time hay batch, độ trễ cho phép |
| Kết quả nhận | ACK kỹ thuật hay xác nhận đã xử lý nghiệp vụ, cách tra cứu |
| Retry/idempotency | Gửi lại thế nào, chống tạo trùng, thứ tự sự kiện và bù trừ |
| Quyền và bảo mật | Xác thực, vai trò/tài khoản dịch vụ, log, bảo vệ dữ liệu |
| Đối soát/giám sát | Số gửi, nhận, xử lý, lỗi, chờ; người nhận cảnh báo |

Ví dụ, WMS gửi thông điệp **GoodsReceiptAccepted** cho GR-001. ERP cần xác định đã xử lý event ID đó chưa, PO/dòng còn hiệu lực không, số lượng và UOM có hợp lệ không, và có ghi nhận giao dịch đúng một lần hay không. **HTTP 200** có thể chỉ báo nhận được thông điệp, không bảo đảm lượng nhận đã được ghi chính xác trong nghiệp vụ.

### 13.1. Xử lý eventual consistency và độ trễ báo cáo

Nếu dữ liệu cập nhật qua batch mỗi 15 phút, báo cáo AP có thể chưa thấy GR mới ngay tại thời điểm Kho xác nhận. Phải công bố **độ trễ cho phép**, dấu thời gian dữ liệu mới nhất, cảnh báo khi quá hạn và cách reconciliation cuối kỳ/ca. Không kết luận sai lệch giữa hai hệ thống ở hai thời điểm khác nhau là lỗi nghiệp vụ khi chưa kiểm tra lịch đồng bộ; ngược lại không chấp nhận độ trễ vượt SLA mà không có owner.

## 14. Liên kết thiết kế to-be với fit-gap và cấu hình

Mỗi step contract phải được đối chiếu với khả năng ERP đã chọn:

1. **Fit chuẩn:** Hệ thống sẵn có đủ input, kiểm soát, output và reporting theo yêu cầu; có demo/test chứng minh.
2. **Fit qua cấu hình:** Tham số, workflow, phân quyền, biểu mẫu hoặc báo cáo chuẩn có thể thiết lập; cần mô tả cấu hình và ca biên.
3. **Gap cần phần mở rộng:** Thiếu quy tắc tính, logic trạng thái hoặc nguồn dữ liệu; cần đặc tả và đánh giá nâng cấp.
4. **Gap tích hợp:** Dữ liệu nguồn/đích ở hệ thống khác; cần interface specification và trách nhiệm hai đầu.
5. **Gap về quy trình:** Người dùng phải thay đổi cách nhập/xác nhận dữ liệu, SOP và đào tạo.
6. **Gap về báo cáo:** Chức năng chạy đúng nhưng số liệu quan sát/đối soát chưa đáp ứng; cần xác định nguồn và logic, không chỉ thêm một màn hình.

**Mẫu đối chiếu:** Yêu cầu REQ-P2P-12 “phân loại GR chưa có hóa đơn” được nối với P2P-04, P2P-05, RPT-P2P-03, mapping GR–invoice và test SIT-P2P-05. Nếu ERP không giữ khóa tham chiếu đến dòng GR, đó là gap dữ liệu/tích hợp hoặc thiết kế, không chỉ là “thiếu report”.

Không tự thay đổi mức ưu tiên Must vì sản phẩm hiện tại chưa đáp ứng. Với mỗi gap cần mô tả phương án, chi phí, phụ thuộc, tiêu chí thử và quyền phê duyệt. Kết quả prototype/cấu hình thử phải có bằng chứng trước khi đóng gap.

## 15. Chuyển ma trận input–output–report thành SIT và UAT

Một thiết kế to-be đầy đủ phải dẫn trực tiếp tới ca kiểm thử. Không chỉ thử từng form, mà phải thử **dòng dữ liệu xuyên qua các bước**.

### 15.1. Bộ ca kiểm thử mẫu cho PO-1008

| Test ID | Dữ liệu/bước | Expected và bằng chứng |
| --- | --- | --- |
| **SIT-P2P-01** | PO-1008/10 được duyệt, 100 chiếc | Kho chỉ nhận được PO hợp lệ, số lượng và ID đúng |
| **SIT-P2P-02** | Nhận 60 chiếc đợt một | GR-001 hợp lệ; remaining_qty 40; RPT-P2P-02 thể hiện đúng |
| **SIT-P2P-03** | Nhận thêm 40 chiếc | GR-002 hợp lệ; lũy kế 100; remaining_qty 0, không đếm GR-001 hai lần |
| **SIT-P2P-04** | Hóa đơn 60 chiếc tham chiếu GR-001 | Khớp PO/GR; số trước thuế 30.000.000 VND theo ca giả định |
| **SIT-P2P-05** | Sau hai GR, mới invoice 60 chiếc | RPT-P2P-03 thể hiện còn 40 chiếc nhận chưa hóa đơn theo quy tắc thử |
| **SIT-P2P-06** | Invoice thêm 40 chiếc | RPT-P2P-03 còn 0 chiếc; số AP chưa trả trước thuế theo ca là 50.000.000 VND |
| **SIT-P2P-07** | Thanh toán 30.000.000 rồi 20.000.000 VND | AP còn 20.000.000 rồi 0 VND; payment ID đối soát được |
| **SIT-P2P-08** | Gửi lại event GR-001 cùng event ID sau timeout | Không phát sinh thêm 60 chiếc nhận; log ghi phát lại/đã xử lý |
| **SIT-P2P-09** | Một user không có quyền sửa GR đã ghi nhận | Bị từ chối; trạng thái/số liệu không đổi, dấu vết có thể kiểm tra |

Lưu ý: Trong **SIT-P2P-05**, kết quả “40 chiếc nhận chưa hóa đơn” chỉ đúng với **mô hình dữ liệu và chính sách giả định** ở mục 6. Nếu một hóa đơn có thể match nhiều GR hoặc có trả hàng, cần expected riêng. Trong **SIT-P2P-07**, bài học giả định không có thuế/phí; khi làm thật phải đối chiếu giá trị thanh toán thực tế.

### 15.2. Định nghĩa hoàn tất cho một bước

Một bước được coi là đạt kiểm thử khi:

- **Input:** Đủ trường, đúng nguồn, quyền và trạng thái; các trường hợp thiếu/sai được xử lý theo thiết kế.
- **Processing:** Quy tắc tính, điều kiện chuyển trạng thái và kiểm soát đúng.
- **Output:** Chứng từ/dữ liệu tạo đúng, giữ khóa tham chiếu, không mất hoặc trùng khi retry.
- **Consumer:** Bên nhận dùng được, xác nhận đúng trạng thái; lỗi có owner và khả năng xử lý lại.
- **Reporting:** Báo cáo tác nghiệp/ngoại lệ/đối soát phản ánh đúng đầu ra và thời điểm.
- **Evidence:** Kết quả có log, chứng từ, bản đối soát và người có thẩm quyền xác nhận.

**SIT đạt không thay cho UAT:** SIT chứng minh luồng hệ thống theo thiết kế, còn UAT để key user và process owner chấp thuận cách vận hành nghiệp vụ; chủ dữ liệu/tài chính/kiểm soát xác nhận nội dung thuộc quyền. Không đánh dấu go-live sẵn sàng chỉ từ việc báo cáo mở được trên giao diện.

## 16. Liên hệ với di chuyển dữ liệu, cutover và hypercare

### 16.1. Di chuyển dữ liệu

Step contract chỉ ra **dữ liệu nào phải tồn tại trước go-live**: danh mục nhà cung cấp, mã hàng, mapping UOM, PO còn mở, GR đã nhận chưa invoice, AP chưa trả và các khóa tham chiếu. Không chuyển số dư tổng hợp mà bỏ mất chi tiết cần cho bước đối chiếu tiếp theo.

Với PO đang mở khi chuyển hệ thống, cần thống nhất:

- PO có được giữ ID cũ hay cần bảng mapping ID cũ/mới?
- Lượng đã nhận, lượng còn nhận và hóa đơn đã ghi nhận tính đến mốc khóa là bao nhiêu?
- Chứng từ nào đã ghi sổ ở hệ thống cũ, chứng từ nào sẽ xử lý tiếp trên ERP mới?
- Bộ báo cáo đối soát dùng cùng thời điểm chốt và nguồn chuẩn nào?
- Ai ký xác nhận dữ liệu đầu kỳ, ai xử lý giao dịch phát sinh giữa lúc trích xuất và mở hệ thống mới?

### 16.2. Cutover

Kế hoạch cutover phải kiểm tra **chuỗi phụ thuộc dữ liệu**: chốt giao dịch ở hệ thống cũ → trích xuất và làm sạch → nạp master/open items → đối soát → bật interface → xác nhận đầu vào cho bước mới → chạy giao dịch mẫu và báo cáo → quyết định go/no-go. Có runbook, người chịu trách nhiệm, thời gian, tiêu chí dừng và phương án khôi phục theo dự án.

### 16.3. Hypercare và vận hành

Sau go-live, theo dõi không chỉ CPU hay ticket mà cả **đầu ra và report theo từng bước**: PR tồn quá hạn, PO chưa nhận, GR chưa invoice, AP không khớp, thanh toán lỗi hoặc sự kiện tích hợp chưa xử lý. Mỗi cảnh báo phải có owner, mức độ ưu tiên, cách kiểm tra nguồn và hướng dẫn khắc phục. Đối chiếu với baseline của dữ liệu khảo sát để nhận diện điểm nghẽn mới.

## 17. Quy tắc bảo mật, chất lượng và mức phục vụ dữ liệu

Không phải mọi đầu ra đều được công khai cho mọi phòng ban. Thiết kế to-be cần tách:

| Yếu tố | Cần được quyết định |
| --- | --- |
| **Quyền xem/sửa/duyệt** | Ai có thể xem giá mua, tài khoản ngân hàng, dữ liệu nhà cung cấp, bút toán hoặc báo cáo chi tiết |
| **Phân tách nhiệm vụ** | Người lập, duyệt, thanh toán hoặc điều chỉnh có được trùng vai trò hay không theo chính sách |
| **Audit trail** | Trường nào thay đổi, ai thay đổi, trước/sau, lý do và ngày giờ |
| **Dữ liệu nhạy cảm** | Giới hạn trích xuất, masking khi thử, retention và quyền chia sẻ cho vendor |
| **Độ trễ** | Bước sau cần dữ liệu trong bao lâu, cảnh báo khi trễ, lịch đồng bộ và thời điểm báo cáo |
| **Tải và hiệu năng** | Khối lượng giao dịch/ngày và giờ cao điểm, số dòng, dữ liệu lịch sử, batch đồng thời |
| **Khôi phục/đối soát** | Cách xử lý khi job thất bại, dữ liệu thiếu/trùng, replay và quy tắc chống nhân đôi |

Yêu cầu như “báo cáo cập nhật nhanh” không đủ kiểm thử. Nên ghi **sự kiện, mức tải, độ trễ cho phép, tỷ lệ lỗi và điều kiện đo** đã được phê duyệt, ví dụ một báo cáo công nợ chỉ được xem là “đã chốt” sau khi bút toán và đối soát của kỳ hoàn tất. Các ngưỡng định lượng phải xuất phát từ khảo sát hiện trạng và nhu cầu vận hành thực tế, không tự đặt thành chuẩn chung.

## 18. Bài tập độc lập: thiết kế input–output–report cho nhận hàng và hóa đơn

**Bối cảnh độc lập với PO-1008:** Một doanh nghiệp triển khai ERP với hệ thống kho hiện hữu. Đơn mua **PO-EX-22** đã duyệt gồm **80 chiếc SKU-B**, đơn giá trước thuế **250.000 VND/chiếc**. Kho đã xác nhận nhận **50 chiếc** theo GR-EX-07; nhà cung cấp gửi hóa đơn **45 chiếc** cùng đơn giá. Chưa có thanh toán. Bài tập **không xét thuế, phí, chiết khấu hoặc sai khác tiền tệ**.

Trong thiết kế hiện tại, Kho gửi sự kiện nhận hàng sang ERP. Kế toán chỉ được đối chiếu các dòng invoice với GR đã xác nhận; hàng nhận nhưng chưa invoice được thể hiện trên một báo cáo ngoại lệ. Một thông điệp sự kiện GR có thể bị gửi lại sau timeout. Doanh nghiệp yêu cầu tài khoản Kho không thể tự ghi nhận hóa đơn AP.

**Yêu cầu học viên:**

1. Viết **step contract** rút gọn cho bước nhận hàng: trigger, ba input bắt buộc, output, consumer và hai kiểm tra dữ liệu.
2. Tính giá trị PO trước thuế, lượng/giá trị còn nhận và lượng/giá trị đã nhận nhưng chưa có invoice theo giả định.
3. Đề xuất các trường khóa để nối PO, GR và invoice mà không đếm trùng.
4. Định nghĩa hai báo cáo: **PO còn nhận** và **GR chưa invoice**, gồm grain, nguồn và đối tượng sử dụng.
5. Viết ba test case: nhận hàng hợp lệ, retry cùng event và user Kho ghi invoice trái quyền.
6. Nêu ai ký xác nhận số lượng nhận, ai xác nhận logic đối chiếu hóa đơn và ai xử lý lỗi tích hợp.

### 18.1. Gợi ý tự đối chiếu

**Phép tính đầu vào:**

\[
\text{Giá trị PO trước thuế}=80\times250.000=20.000.000\ \text{VND}
\]

\[
\text{Lượng chưa nhận}=80-50=\mathbf{30\ chiếc}
\]

\[
\text{Giá trị chưa nhận theo giá PO}=30\times250.000=\mathbf{7.500.000\ VND}
\]

\[
\text{Nhận chưa invoice}=50-45=\mathbf{5\ chiếc}
\]

\[
\text{Giá trị nhận chưa invoice theo giá PO}=5\times250.000=\mathbf{1.250.000\ VND}
\]

**Hóa đơn 45 chiếc** có giá trị trước thuế **45 × 250.000 = 11.250.000 VND**. Khi đủ điều kiện ghi nhận, con số này có thể đi vào AP theo mô hình đơn giản của đề, nhưng không đồng nhất với tổng PO hoặc lượng chưa nhận.

| Hạng mục | Đáp án tham khảo |
| --- | --- |
| **Trigger** | PO đã được phê duyệt, còn lượng chờ nhận |
| **Input** | PO ID/line ID, item ID/UOM, lượng còn nhận, kho và tài khoản có quyền |
| **Kiểm tra** | Mã hàng hợp lệ; lượng nhận không vượt ngưỡng; user có quyền tại kho |
| **Output** | GR-EX-07 được xác nhận 50 chiếc, ID sự kiện và trạng thái nhận |
| **Consumer** | Tồn kho và Kế toán AP dùng dữ liệu GR để đối chiếu invoice |
| **PO còn nhận** | Grain theo PO line; ordered_qty 80, received_qty 50, remaining_qty 30 |
| **GR chưa invoice** | Grain theo GR line/quan hệ invoice; received_qty 50, matched_invoiced_qty 45, còn 5 |
| **Khóa** | po_id + po_line_id; gr_id + gr_line_id; invoice_id + invoice_line_id; mapping tham chiếu giữa các dòng |
| **Owner** | Trưởng Kho ký số lượng nhận; AP/Kế toán ký logic invoice; IT/đối tác xử lý interface theo SOW |

**Ca thử tham khảo:**

- **EX-P2P-01:** Nhận hợp lệ 50 chiếc → tạo đúng một GR, lượng PO còn 30, báo cáo cập nhật khi dữ liệu có hiệu lực.
- **EX-P2P-02:** Gửi lại cùng event ID sau timeout → không cộng thêm 50 chiếc; log ghi nhận việc phát lại/đã xử lý.
- **EX-P2P-03:** Tài khoản Kho cố tạo hoặc ghi nhận AP invoice trái quyền → bị từ chối, không làm thay đổi công nợ; có dấu vết kiểm tra.

Trong bài tập, “5 chiếc nhận chưa invoice” chỉ đúng vì không có trả hàng, đảo, hóa đơn tạm hoặc quy tắc đặc biệt nào khác. Trong dự án thực, cần mở rộng ca thử theo các ngoại lệ đã được phê duyệt.

## 19. Những sai lầm thường gặp khi thiết kế dữ liệu từng bước

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ mô tả tác vụ, không mô tả input/output | Bước sau không biết cần nhận dữ liệu nào | Step contract có trường bắt buộc, trạng thái và consumer |
| Nhầm output với report | Thiếu dữ liệu gốc hoặc chỉ có file xuất không truy vết được | Phân biệt chứng từ/sự kiện với cách xem/tổng hợp dữ liệu |
| Không ghi source of truth | Nhiều hệ thống sửa cùng một mã hoặc trạng thái | Chốt owner và nguồn chuẩn theo đối tượng dữ liệu |
| Chỉ liên kết bằng số chứng từ đầu | Sai khi có nhiều dòng, nhiều lần nhận, nhiều hóa đơn | Thiết kế khóa dòng và quan hệ tham chiếu |
| Không định nghĩa grain báo cáo | Join làm nhân đôi số lượng/giá trị | Chốt cấp quan sát và quy tắc tổng hợp |
| Gộp “đã gửi” với “đã xử lý” | Báo cáo sai trạng thái, mất/trùng giao dịch | Hợp đồng trạng thái và xác nhận nghiệp vụ đầu nhận |
| Không xét giao dịch một–nhiều | Nhận/hóa đơn từng phần bị ghi sai | Thử nhiều GR/invoice/payment cho một PO |
| Chỉ kiểm thử ca chuẩn | Ngoại lệ hủy, sửa, retry phá vỡ dữ liệu | Ma trận ca lỗi, biên, đảo và quyền |
| Dùng dữ liệu thiếu để chạy qua SIT | Sai số được chuyển sang bước sau và khó tìm nguồn | Dữ liệu không đạt phải có owner, hàng đợi lỗi và đối soát |
| Báo cáo không có ngày chốt và nguồn | Các bộ phận tranh luận vì số liệu khác thời điểm | Chốt kỳ, độ trễ, refresh và phương pháp đối soát |
| Không phân tách quyền dữ liệu và quyền duyệt | Người sai vai trò có thể sửa bút toán hoặc hóa đơn | Ma trận quyền và thử tình huống bị từ chối |
| Không đưa thông tin open items vào migration | Sau go-live không tiếp tục xử lý được PO/GR/AP cũ | Danh mục dữ liệu cần chuyển theo step contract |
| Đóng issue khi IT thông báo sửa xong | Báo cáo hoặc bước sau vẫn sai | Kiểm thử hồi quy toàn luồng và người nghiệp vụ xác nhận |

## 20. Checklist chốt thiết kế quy trình đích theo dữ liệu

- [ ] Mỗi quy trình có trigger, phạm vi, kết quả cuối và E2E process owner.
- [ ] Mỗi bước quan trọng có step ID, mô tả, input, xử lý, output, consumer và trạng thái hoàn tất.
- [ ] Đầu vào có source of truth, ID tham chiếu, trường bắt buộc, quy tắc hiệu lực và chủ dữ liệu.
- [ ] Có từ điển dữ liệu và mapping cho UOM, đồng tiền, mã tổ chức, khách hàng/nhà cung cấp và trạng thái.
- [ ] Đã nêu rõ quan hệ một–nhiều/nhiều–nhiều giữa chứng từ và tránh trùng ở cấp dòng.
- [ ] Đã phân biệt dữ liệu tạo/cập nhật với sự kiện, log và báo cáo dẫn xuất.
- [ ] Từng handoff có điều kiện bên nhận chấp nhận, deadline, owner và xử lý ngoại lệ.
- [ ] Đã xác định quyền xem/sửa/duyệt, phân tách nhiệm vụ và bằng chứng kiểm soát.
- [ ] Các báo cáo vận hành, ngoại lệ, đối soát và KPI có ID, owner, grain, nguồn, logic và thời điểm chốt.
- [ ] Có data lineage cho các chỉ số và bút toán trọng yếu; đối soát cùng thời điểm giữa nguồn và đích.
- [ ] Có ca kiểm thử cho nháp/duyệt/ghi sổ, nhận từng phần, hủy/đảo, thiếu dữ liệu, timeout và retry.
- [ ] Phần ERP chuẩn/cấu hình và gap cần tùy chỉnh/tích hợp đã được phân loại, có bằng chứng kiểm chứng.
- [ ] Các deliverable dữ liệu, báo cáo, interface và test đã được đưa vào phạm vi đối tác/SOW với tiêu chí nghiệm thu.
- [ ] Danh mục dữ liệu phải di chuyển, nhất là open items và khóa tham chiếu, đã được ký xác nhận.
- [ ] Kế hoạch SIT/UAT có expected ở từng bước, báo cáo và cuối luồng; đúng người ký phần nghiệp vụ/dữ liệu/tài chính.
- [ ] Cutover có đối soát, chuỗi phụ thuộc và kiểm tra dữ liệu đầu ra trước mở vận hành.
- [ ] Hypercare có dashboard/ticket gắn với bước lỗi, số liệu sai, owner và hướng dẫn xử lý.

**Kết quả mong đợi:** Thiết kế quy trình đích đạt chất lượng khi **mỗi bước biết mình nhận gì, tạo gì, ai sử dụng kết quả, báo cáo nào chứng minh đúng và làm gì khi dữ liệu không đạt**. Gắn chặt đầu vào–đầu ra–báo cáo theo ID, trạng thái, kiểm soát và bằng chứng sẽ giúp doanh nghiệp triển khai ERP xuyên phòng ban, chuyển đổi dữ liệu an toàn, kiểm thử có căn cứ và vận hành có thể theo dõi/đối soát sau go-live.
