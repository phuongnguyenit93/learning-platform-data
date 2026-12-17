# Liên kết chứng từ, dữ liệu chủ và bút toán giữa các phân hệ ERP

## 1. Vì sao phải nhìn theo chuỗi giao dịch xuyên suốt?

Triển khai ERP không chỉ là làm cho từng phân hệ bán hàng, mua hàng, kho và kế toán hoạt động riêng lẻ. Giá trị của hệ thống nằm ở khả năng ghi nhận **một sự kiện kinh doanh nhất quán** qua nhiều bước, để nhân viên có thể theo dõi chứng từ từ nguồn phát sinh đến kết quả giao hàng, thanh toán và ghi sổ.

Ví dụ: bộ phận bán hàng xác nhận đơn cho khách; kho thực xuất hàng; kế toán ghi nhận hóa đơn và công nợ; sau đó ngân hàng báo khách đã thanh toán. Nếu bốn bước dùng các mã khách hàng khác nhau hoặc không liên kết số chứng từ, doanh nghiệp khó biết khoản tiền nào thuộc đơn nào, số lượng nào đã giao và vì sao sổ cái không khớp tồn kho.

Trong phạm vi **ERP_IMPLEMENTATION**, liên kết này tác động trực tiếp đến lựa chọn giải pháp, khảo sát fit–gap, thiết kế tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử đầu–cuối, chuyển đổi hệ thống, nghiệm thu và hỗ trợ vận hành.

Ba lớp thông tin cần phân biệt:

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Dữ liệu chủ (master data)** | Giao dịch đang nói đến *ai, hàng hóa nào, đơn vị và quy tắc nào*? | Mã khách, nhà cung cấp, vật tư, đơn vị tính, kho, tài khoản, điều kiện thanh toán. |
| **Chứng từ/giao dịch (transactional documents)** | *Sự kiện nào* đã được đề nghị, chấp thuận, thực hiện, lập hóa đơn hoặc thanh toán? | Đơn mua, phiếu nhập kho, hóa đơn nhà cung cấp, đơn bán, phiếu xuất kho, hóa đơn bán. |
| **Bút toán và số liệu sổ (accounting entries)** | *Ảnh hưởng tài chính nào* phải ghi ở đâu, kỳ nào và theo quy tắc nào? | Tăng hàng tồn, tăng công nợ phải trả, ghi doanh thu, giá vốn, công nợ phải thu. |

**Nguyên tắc cốt lõi:** mỗi chứng từ phải gắn đúng dữ liệu chủ; mỗi giao dịch làm phát sinh ghi sổ phải truy vết được tới bút toán; các trạng thái và số liệu giữa các phân hệ phải đối soát được. Không phải mọi chứng từ đều sinh bút toán ngay: yêu cầu mua hoặc báo giá thường là cam kết/quy trình, còn việc ghi nhận kế toán phụ thuộc sự kiện và chính sách đã cấu hình.

## 2. Từ sự kiện kinh doanh đến chứng từ và bút toán

### 2.1. Sự kiện không đồng nghĩa chứng từ

**Sự kiện kinh doanh** là điều xảy ra trong thực tế, chẳng hạn nhận hàng, giao hàng, phê duyệt giảm giá hoặc thanh toán. **Chứng từ** là bản ghi thể hiện sự kiện, yêu cầu hoặc xác nhận đó. Một sự kiện có thể được thể hiện qua nhiều chứng từ có mục đích khác nhau; một chứng từ có thể gồm nhiều dòng hàng hoặc được thực hiện từng phần.

Ví dụ, đơn mua 100 chiếc có thể được giao trong hai đợt: 60 chiếc và 40 chiếc. Đơn mua là một chứng từ, nhưng có hai phiếu nhận hàng; nhà cung cấp có thể phát hành một hoặc nhiều hóa đơn. ERP phải giữ mối liên hệ và tính đúng số lượng **đã đặt – đã nhận – đã lập hóa đơn – còn mở**, thay vì tự giả định quan hệ một-một.

### 2.2. Mỗi chứng từ có vòng đời riêng

| Loại chứng từ | Trạng thái minh họa | Điều cần kiểm soát |
|---|---|---|
| Đơn mua | Nháp → chờ duyệt → được duyệt → nhận từng phần → hoàn tất/đóng | Quyền duyệt, hạn mức, khối lượng còn được nhận. |
| Phiếu nhận hàng | Đang tạo → xác nhận/ghi nhận → đảo/hủy theo quy trình | Số lượng và đơn vị tính, vị trí kho, lô/serial, kỳ ghi nhận. |
| Hóa đơn nhà cung cấp | Đang nhập → đối chiếu → ghi sổ → thanh toán/đóng | Hóa đơn trùng, giá và thuế, số lượng đã nhận, quyền duyệt. |
| Đơn bán | Nháp → xác nhận → giao từng phần → hoàn thành/hủy | Hạn mức tín dụng, giữ tồn, sửa sau xác nhận. |
| Phiếu xuất/giao hàng | Chuẩn bị → xuất xác nhận → hoàn tất/điều chỉnh | Tồn có thể xuất, số lượng thực xuất, mã kho, hàng hoàn. |
| Hóa đơn bán | Dự thảo → phát hành/ghi sổ → đã thanh toán/điều chỉnh | Sự kiện ghi nhận doanh thu, thuế, điều chỉnh hợp lệ. |
| Bút toán sổ cái | Nháp → phê duyệt/ghi sổ → điều chỉnh/đảo theo quy định | Cân Nợ–Có, tài khoản, kỳ kế toán, truy vết nguồn. |

Tên trạng thái và thời điểm ghi sổ phụ thuộc thiết kế, phiên bản ERP, chính sách kế toán và yêu cầu pháp lý. Bảng này minh họa logic cần khảo sát, **không áp đặt một bộ trạng thái bắt buộc cho mọi hệ thống**.

### 2.3. Quan hệ chứng từ có thể là một-nhiều hoặc nhiều-nhiều

| Quan hệ | Ví dụ | Điều kiện kiểm tra |
|---|---|---|
| Một → một | Một phiếu nhận được lập từ một đơn mua nhỏ | Chỉ đúng trong tình huống cụ thể, không coi là quy tắc chung. |
| Một → nhiều | Một đơn mua được nhận ba đợt | Tổng số lượng đã nhận không vượt điều kiện đơn mua được phép. |
| Nhiều → một | Nhiều phiếu giao được tổng hợp lên một hóa đơn theo chính sách | Vẫn truy được mỗi dòng hóa đơn về từng lần giao. |
| Nhiều ↔ nhiều | Một hóa đơn nhà cung cấp đối chiếu nhiều phiếu nhận của nhiều đơn mua | Có bảng liên kết theo dòng và số lượng/giá trị đối chiếu. |
| Đảo/điều chỉnh | Phiếu hoàn hàng tham chiếu giao hàng và hóa đơn gốc | Giữ lịch sử, không xóa mất giao dịch đã ghi nhận. |

Điểm thiết kế quan trọng là **lưu quan hệ ở mức dòng chứng từ khi cần**, không chỉ ở phần đầu chứng từ. Nếu một dòng đặt mua được giao một phần, hệ thống phải biết phần nào còn mở.

## 3. Dữ liệu chủ là nền tảng để liên kết đúng

Hai phân hệ có thể hiển thị cùng tên khách hàng nhưng dùng ID khác nhau. Khi đó, tự động chuyển chứng từ vẫn có thể tạo giao dịch sai đối tượng. Trước khi thiết kế kết nối, cần làm rõ ai quản lý dữ liệu chủ, khóa nhận dạng, quy tắc hiệu lực và cách xử lý xung đột.

### 3.1. Những nhóm dữ liệu chủ thường gặp

| Đối tượng | Trường quan trọng | Phân hệ sử dụng | Rủi ro nếu không thống nhất |
|---|---|---|---|
| Khách hàng | Mã khách, pháp nhân, địa chỉ lập hóa đơn, điều kiện thanh toán, hạn mức | Bán hàng, công nợ phải thu, CRM | Lập hóa đơn sai khách; không khớp công nợ. |
| Nhà cung cấp | Mã nhà cung cấp, tài khoản thanh toán, điều kiện thanh toán, trạng thái | Mua hàng, công nợ phải trả, ngân hàng | Thanh toán trùng/sai; đối chiếu hóa đơn khó khăn. |
| Hàng hóa/vật tư | SKU, loại hàng, đơn vị tính chuẩn, quy đổi, nhóm định giá, lô/serial | Bán, mua, kho, kế toán, sản xuất | Sai lượng, sai tồn và giá vốn. |
| Kho/vị trí | Mã kho, địa điểm, trạng thái tồn, quyền xuất nhập | WMS/kho, mua, bán, kế toán | Giao nhầm kho, bỏ sót tồn chưa khả dụng. |
| Tài khoản kế toán | Mã tài khoản, đơn vị hạch toán, nhóm tài khoản, điều kiện ghi sổ | AR/AP, kho, tài sản, GL | Ghi sai tài khoản, khó hợp nhất báo cáo. |
| Trung tâm chi phí/dự án | Mã bộ phận, cost center, dự án, ngày hiệu lực | Mua hàng, chi phí, GL, báo cáo quản trị | Chi phí sai bộ phận hoặc không xác định chủ ngân sách. |
| Thuế và điều kiện giá | Mã thuế, phạm vi hiệu lực, quy tắc tính, tiền tệ, bảng giá | Mua/bán, hóa đơn, kế toán | Tính thuế/giá sai khi chính sách thay đổi. |

**Dữ liệu giao dịch** như số hóa đơn, ngày nhận hàng hoặc số lượng thực xuất không phải dữ liệu chủ; chúng phải **tham chiếu** dữ liệu chủ và lưu được giá trị liên quan tại thời điểm phát sinh. Nếu giá bán hoặc tên hàng thay đổi, lịch sử chứng từ đã phát hành không được âm thầm biến thành giá/tên mới.

### 3.2. Nguồn có thẩm quyền và quản trị thay đổi

Với từng đối tượng hoặc thuộc tính cần xác định:

1. **Ai được tạo, sửa, duyệt và ngừng sử dụng?** Ví dụ, bán hàng không tự ý sửa thông tin thanh toán của nhà cung cấp.
2. **Nguồn có thẩm quyền là đâu?** Trong môi trường tích hợp, CRM có thể quản lý liên hệ; ERP quản lý hạn mức tín dụng. Không tự mặc định một hệ thống luôn làm chủ mọi thuộc tính.
3. **Khóa nào là duy nhất?** Mã hệ thống, mã nghiệp vụ, pháp nhân và điều kiện không tái sử dụng mã đã gây nhầm lịch sử.
4. **Dữ liệu có thời điểm hiệu lực nào?** Đơn vị tính, giá, tài khoản và mã thuế có thể đổi theo ngày; giao dịch lịch sử cần giữ ngữ cảnh.
5. **Dữ liệu bị lỗi xử lý thế nào?** Tạo mã trùng, thiếu ánh xạ, sai đơn vị tính, mã bị khóa hoặc không có quyền.
6. **Bằng chứng chất lượng lấy từ đâu?** Danh mục chuẩn, nhật ký sửa đổi, báo cáo trùng mã, số liệu đối soát.

### 3.3. Khóa liên kết và bản đồ ánh xạ

Ví dụ, cùng một sản phẩm được gọi:

| Hệ thống | Mã | Đơn vị |
|---|---|---|
| CRM bán hàng | HH-100 | Hộp |
| WMS | SKU-0100 | Chiếc |
| Kế toán cũ | VT100 | Chiếc |
| Danh mục chuẩn dự kiến | ITEM-001 | Chiếc; **1 hộp = 10 chiếc** theo danh mục được duyệt |

Khi nhập đơn **3 hộp** ở CRM, chỉ có thể diễn giải thành **30 chiếc** tại WMS nếu mapping đúng mã, đơn vị và **thời điểm hiệu lực**. Bảng ánh xạ không chỉ chứa hai cột mã; nó cần đơn vị, quy tắc chuyển đổi, phạm vi pháp nhân, ngày hiệu lực, chủ duyệt và cách xử lý mã chưa ánh xạ.

Trong vận hành hoặc migration, nếu thiếu mapping, nên **chặn/đưa giao dịch vào hàng đợi lỗi có thể theo dõi** theo chính sách. Tự đoán mã gần giống có thể làm sai tồn hoặc bút toán. Không dùng quy tắc đổi đơn vị thiếu căn cứ làm ví dụ cho dữ liệu thực.

## 4. Bản đồ đầu–cuối: từ chứng từ nguồn đến sổ cái

Ba dòng nghiệp vụ cần được nhìn liên kết:

~~~mermaid
flowchart TB
    MD["Dữ liệu chủ: khách, NCC, hàng, kho, tài khoản, thuế"] --> PO["Đơn mua PO"]
    MD --> SO["Đơn bán SO"]
    PO --> GR["Phiếu nhận hàng GR"]
    GR --> APINV["Hóa đơn nhà cung cấp"]
    APINV --> APPAY["Thanh toán NCC"]
    SO --> OUT["Phiếu xuất / giao hàng"]
    OUT --> ARINV["Hóa đơn bán"]
    ARINV --> ARPAY["Thu tiền khách"]
    GR --> INV["Sổ phụ hàng tồn"]
    OUT --> INV
    APINV --> AP["Sổ phụ công nợ phải trả"]
    APPAY --> AP
    ARINV --> AR["Sổ phụ công nợ phải thu"]
    ARPAY --> AR
    INV --> GL["Sổ cái GL và báo cáo"]
    AP --> GL
    AR --> GL
~~~

Sơ đồ là **mô hình logic minh họa**; trong một ERP, một số bút toán có thể phát sinh từ phiếu nhận/xuất trước khi lập hóa đơn, còn một số chỉ phát sinh khi sự kiện kế toán đủ điều kiện. Mối liên hệ được lưu qua ID chứng từ nguồn, số dòng, posting reference và sổ phụ. Sơ đồ không hàm ý mọi chứng từ đều ghi trực tiếp một bút toán.

### 4.1. Ma trận chứng từ và thời điểm tác động

| Luồng | Chứng từ | Kết quả vận hành | Tác động kế toán thường gặp trong hệ thống kê khai thường xuyên* |
|---|---|---|---|
| Mua hàng | Yêu cầu mua và đơn mua | Phê duyệt nhu cầu, cam kết mua | Thường chưa ghi sổ cái tại bước tạo đơn. |
| Mua hàng | Phiếu nhận hàng | Xác nhận hàng đã nhận, tăng tồn vật lý | Có thể ghi tăng tồn và khoản phải đối chiếu hóa đơn (GR/IR). |
| Mua hàng | Hóa đơn nhà cung cấp | Xác lập số phải trả, thuế liên quan | Ghi công nợ, thuế đầu vào nếu đủ điều kiện, tất toán tài khoản trung gian. |
| Mua hàng | Thanh toán | Giảm số dư phải trả | Giảm tiền/ngân hàng và công nợ phải trả. |
| Bán hàng | Đơn bán và giữ tồn | Ghi yêu cầu giao hàng, khả năng đáp ứng | Thường chưa ghi doanh thu chỉ vì đã tạo đơn. |
| Bán hàng | Xuất kho/giao hàng | Giảm tồn theo số lượng xuất thực | Có thể ghi giá vốn và giảm tồn theo chính sách. |
| Bán hàng | Hóa đơn bán | Ghi công nợ phải thu và doanh thu/thuế khi đủ điều kiện | Ghi phải thu, doanh thu, thuế đầu ra theo quy tắc áp dụng. |
| Bán hàng | Thu tiền | Đối trừ khoản phải thu | Tăng tiền/ngân hàng, giảm công nợ phải thu. |

*Việc ghi nhận cụ thể phải dựa trên hệ thống sổ, chuẩn mực kế toán, chính sách ghi nhận và quy định thuế được áp dụng. Ví dụ trong bài giả định doanh thu và sự kiện lập hóa đơn cùng đủ điều kiện ghi nhận; không coi mọi thời điểm phát hành hóa đơn là thời điểm ghi nhận doanh thu trong mọi tình huống.*

## 5. Thiết kế định danh và khả năng truy vết chứng từ

Muốn đi từ sổ cái về chứng từ gốc, cần quy ước **định danh ổn định** và mối quan hệ trên từng dòng giao dịch.

### 5.1. Các khóa thường cần ghi

| Khóa/trường | Mục đích |
|---|---|
| Company/Legal entity ID | Ngăn trộn chứng từ của hai pháp nhân có cùng số hiển thị. |
| System ID, document type, document ID | Xác định duy nhất chứng từ và hệ thống phát sinh. |
| Line ID | Phân biệt nhiều dòng vật tư, giá trị, thuế hoặc lần giao. |
| Source document/line reference | Liên hệ chứng từ đang xét với đơn hàng, phiếu giao, phiếu nhận hoặc hóa đơn gốc. |
| Master-data ID và mapping version | Truy lại đối tượng, mã chuẩn và quy tắc chuyển đổi tại thời điểm xử lý. |
| Posting ID, journal ID và fiscal period | Liên kết chứng từ nghiệp vụ đến bút toán và kỳ sổ cái. |
| External transaction/event ID | Đối chiếu giao dịch từ POS, WMS, ngân hàng hoặc hệ thống khác. |
| Timestamp, currency, UoM, exchange rate | Giải thích thứ tự xử lý và phép quy đổi. |
| Original/reversal reference | Biết giao dịch nào bị hoàn/hủy/đảo, tránh xóa mất lịch sử. |

Nếu các hệ thống đều dùng số chứng từ “000123”, không thể chỉ ghép theo chuỗi “000123”. Khóa liên kết phải xét **hệ thống nguồn, pháp nhân, loại chứng từ và trường hợp cần thiết là dòng**.

### 5.2. Liên kết một-nhiều và xử lý giao từng phần

Giả sử:

~~~text
PO-1001, dòng 10: Đặt 100 chiếc
    GR-2001, dòng 1: Nhận 60 chiếc, tham chiếu PO-1001/10
    GR-2002, dòng 1: Nhận 40 chiếc, tham chiếu PO-1001/10
    INV-3001: Nhà cung cấp lập hóa đơn cho 100 chiếc
        Đối chiếu với GR-2001/1 và GR-2002/1
~~~

Kiểm tra cần thực hiện: **số đã nhận = 60 + 40 = 100**; số còn được nhận theo đơn là 0; tổng số đã đối chiếu hóa đơn không vượt số được phép theo quy tắc. Nếu hóa đơn chỉ có 80 chiếc, hệ thống cần giữ 20 chiếc đã nhận nhưng chưa lập hóa đơn; nếu có hóa đơn vượt số lượng/giá trị cho phép, quy trình kiểm soát phải phát hiện.

### 5.3. Kết nối sổ phụ với sổ cái

Sổ phụ (subledger) theo dõi chi tiết từng khách hàng, nhà cung cấp, vật tư hoặc tài sản. Sổ cái (general ledger, GL) tổng hợp các ảnh hưởng tài chính theo tài khoản và kỳ. **Cầu nối kiểm toán** cần đi được hai chiều:

- Từ hóa đơn khách → công nợ khách → bút toán phải thu và doanh thu/thuế → báo cáo số dư.
- Từ dòng tài khoản phải trả trên GL → sổ phụ nhà cung cấp → hóa đơn → đơn mua/phiếu nhận.
- Từ dòng tài khoản tồn kho trên GL → biến động và định giá tồn → phiếu nhập/xuất → chứng từ nguồn.

Một hệ thống ghi đúng số tổng nhưng không truy ra dòng nghiệp vụ sẽ khó điều tra sai lệch, khiếu nại hoặc kiểm toán.

## 6. Luồng mua hàng đến thanh toán (Procure-to-Pay)

Quy trình điển hình:

**Yêu cầu mua → phê duyệt → đơn mua (PO) → nhận hàng/dịch vụ → đối chiếu hóa đơn nhà cung cấp → ghi công nợ → thanh toán → đối soát ngân hàng/GL.**

### 6.1. Dữ liệu chủ chi phối quy trình

Nhà cung cấp (trạng thái, điều kiện thanh toán, tài khoản nhận tiền), vật tư (mã, đơn vị tính, nhóm định giá), kho, pháp nhân, trung tâm chi phí và tài khoản hạch toán phải được thống nhất. Nếu nhà cung cấp có hai mã, doanh nghiệp có thể trả trùng hóa đơn; nếu mã vật tư mang sai đơn vị tính, phiếu nhận và công nợ có thể khớp tiền nhưng lệch lượng.

### 6.2. Kiểm soát khớp chứng từ

- **Khớp hai chiều:** đơn mua với hóa đơn theo điều kiện nghiệp vụ.
- **Khớp ba chiều (3-way match):** đơn mua, xác nhận nhận hàng và hóa đơn; kiểm số lượng, giá và các sai lệch theo ngưỡng phê duyệt.
- **Hóa đơn không gắn PO:** nếu chính sách cho phép, cần tuyến duyệt, kiểm tra trùng và căn cứ chi phí riêng.
- **Hàng nhận nhưng chưa có hóa đơn:** cần theo dõi số đã nhận chưa lập hóa đơn (tài khoản trung gian GR/IR nếu áp dụng).
- **Hóa đơn trước hoặc sau khi nhận:** thiết kế phải xử lý thời điểm, sai lệch tỷ giá, hàng thiếu, hàng trả và kỳ kế toán.

### 6.3. Bút toán minh họa cho một lô hàng

**Giả định chỉ để học:**

- Công ty mua **100 chiếc SKU-A**, đơn giá chưa thuế **200.000 đồng/chiếc**.
- Giá trị chưa thuế **20.000.000 đồng**; mức thuế mô phỏng **10%**, tương đương **2.000.000 đồng**.
- Thuế đầu vào trong ví dụ giả định đủ điều kiện ghi nhận riêng; doanh nghiệp áp dụng ghi nhận hàng tồn theo phương pháp kê khai thường xuyên và tài khoản trung gian hàng nhận–chờ hóa đơn (GR/IR).
- Không có cước, chiết khấu, chênh lệch tỷ giá hoặc chênh số lượng; tài khoản dưới đây là **tên chức năng**, không áp đặt mã tài khoản pháp định.

**Khi nhận 100 chiếc:**

| Nợ | Có | Số tiền | Nguồn chứng từ |
|---|---|---:|---|
| Hàng tồn kho | GR/IR – hàng nhận chờ hóa đơn | 20.000.000 đồng | Phiếu nhận GR-2001 |

**Khi ghi nhận hóa đơn nhà cung cấp:**

| Nợ | Có | Số tiền | Nguồn chứng từ |
|---|---|---:|---|
| GR/IR | Công nợ phải trả | 20.000.000 đồng | Hóa đơn AP-3001 đối chiếu GR |
| Thuế đầu vào | Công nợ phải trả | 2.000.000 đồng | Dòng thuế của AP-3001 |

Sau hai bước: tồn tăng 20.000.000 đồng; GR/IR về 0; công nợ phải trả tăng **22.000.000 đồng**; số thuế đầu vào ghi nhận riêng 2.000.000 đồng theo giả định.

Khi thanh toán đủ hóa đơn, có thể ghi **Nợ công nợ phải trả 22.000.000 / Có tiền hoặc ngân hàng 22.000.000**. Phải lưu liên kết giữa lệnh chi, giao dịch ngân hàng, đối tượng nhà cung cấp và hóa đơn được tất toán. Nếu thanh toán một phần, số dư còn mở phải phản ánh đúng phần chưa chi.

**Bài học:** chứng từ nhận hàng tạo cơ sở kiểm soát lượng; hóa đơn xác lập phải trả; bút toán ghi nhận tại các sự kiện thích hợp. Không tạo hai lần hàng tồn chỉ vì cả nhận hàng và hóa đơn đều chứa cùng giá trị hàng.

## 7. Luồng bán hàng đến thu tiền (Order-to-Cash)

Luồng điển hình:

**Báo giá/đơn bán (SO) → kiểm tra tín dụng và tồn → giữ hàng → soạn/xuất/giao → xác nhận hoàn thành nghĩa vụ → hóa đơn/ghi nhận phải thu → thu tiền và đối trừ.**

### 7.1. Những liên kết cần giữ

Đơn bán tham chiếu khách hàng, hàng hóa, giá, tiền tệ, điều kiện thanh toán và kho; phiếu giao tham chiếu **đúng dòng đơn bán**; hóa đơn tham chiếu đơn hoặc phiếu giao theo chính sách; công nợ tham chiếu hóa đơn; chứng từ thu tiền và sao kê tham chiếu khoản phải thu cần đối trừ.

Với đơn giao từng phần, cần biết bao nhiêu đã giao, bao nhiêu đã lập hóa đơn, còn lại bao nhiêu. Không tự đóng đơn khi chỉ giao một phần, và không ghi doanh thu trùng khi hệ thống nhận cùng sự kiện giao hàng nhiều lần.

### 7.2. Ví dụ xuất kho, hóa đơn và công nợ

Tiếp tục giả định **công ty vừa nhập 100 chiếc SKU-A** ở mục 6. Khách đặt và được giao **30 chiếc**; giá bán chưa thuế **350.000 đồng/chiếc**; giá vốn trên mỗi chiếc xuất là **200.000 đồng** theo giả định đơn giản. Thuế suất minh họa **10%**; hóa đơn được lập tại thời điểm điều kiện ghi nhận doanh thu đã đáp ứng.

Tính số liệu:

- Doanh thu chưa thuế: 30 × 350.000 = **10.500.000 đồng**.
- Thuế đầu ra minh họa: 10.500.000 × 10% = **1.050.000 đồng**.
- Tổng phải thu: **11.550.000 đồng**.
- Giá vốn của hàng xuất: 30 × 200.000 = **6.000.000 đồng**.

**Bút toán xuất kho/giá vốn theo giả định kê khai thường xuyên:**

| Nợ | Có | Số tiền | Nguồn |
|---|---|---:|---|
| Giá vốn hàng bán | Hàng tồn kho | 6.000.000 đồng | Phiếu xuất/giao hàng OUT-4001 |

**Bút toán khi đủ điều kiện ghi nhận doanh thu và hóa đơn:**

| Nợ | Có | Số tiền | Nguồn |
|---|---|---:|---|
| Công nợ phải thu | Doanh thu bán hàng | 10.500.000 đồng | Hóa đơn AR-5001 |
| Công nợ phải thu | Thuế đầu ra | 1.050.000 đồng | Dòng thuế AR-5001 |

Số dư phải thu là **11.550.000 đồng** khi khách chưa thanh toán. Nếu khách trả đủ sau đó: **Nợ tiền/ngân hàng 11.550.000 / Có công nợ phải thu 11.550.000**, kèm liên kết đến giao dịch thu tiền và hóa đơn.

**Tồn kho cuối kỳ trong ví dụ:** 100 − 30 = **70 chiếc**, trị giá **14.000.000 đồng** nếu không có thêm giao dịch, chênh lệch giá hay thay đổi phương pháp định giá. Lợi nhuận gộp từ lượt bán này là **10.500.000 − 6.000.000 = 4.500.000 đồng**, chưa trừ chi phí khác.

**Lưu ý chuyên môn:** quy tắc thuế và thời điểm ghi nhận doanh thu, hàng tồn, giá vốn phụ thuộc loại giao dịch, điều kiện giao hàng, chính sách và chuẩn mực áp dụng. Các tài khoản và thuế suất trong bài chỉ mô phỏng quan hệ dữ liệu–chứng từ–bút toán; phải được tài chính/kế toán xác nhận trước khi cấu hình hệ thống thực tế.

## 8. Liên hệ giữa hai luồng qua tồn kho và sổ phụ

Luồng mua và luồng bán không nhất thiết có quan hệ **đơn mua → đơn bán** trực tiếp. Cầu nối của hai luồng có thể là **cùng mã vật tư, kho, lô/serial và sổ biến động tồn**.

~~~text
PO-1001 (100 chiếc SKU-A) -> GR-2001 (+100 chiếc, +20 triệu đồng)
                                  |
                                  v
                           Stock ledger SKU-A
                                  |
                                  v
SO-6001 (30 chiếc SKU-A) -> OUT-4001 (-30 chiếc, -6 triệu đồng)
                                  |
                                  v
                     Tồn cuối: 70 chiếc / 14 triệu đồng

AP-3001 -> AP subledger -> GL: phải trả 22 triệu đồng
AR-5001 -> AR subledger -> GL: phải thu 11,55 triệu đồng
GR/OUT  -> Inventory subledger -> GL: tồn 14 triệu đồng
~~~

Ví dụ trên chưa có thanh toán. **Báo cáo mua hàng, kho, bán hàng và kế toán phải giải thích được cùng các con số**, nhưng nguồn tính từng chỉ tiêu là khác nhau: lượng kho theo giao dịch vật lý; giá trị tồn theo quy tắc định giá; phải thu/phải trả theo chứng từ tài chính còn mở.

Nếu doanh nghiệp theo dõi **lô, serial, dự án hoặc đơn hàng đặt riêng**, có thể cần liên kết bổ sung để truy được cụ thể lô hàng nào đã giao cho khách. Việc chỉ trùng SKU không chứng minh một đơn bán sử dụng đúng một phiếu nhận nào khi tồn có nhiều lô hoặc nhiều mức giá.

## 9. Kiểm soát bút toán tự động giữa các phân hệ

Một ERP thường có quy tắc định khoản theo **loại giao dịch, nhóm vật tư, pháp nhân, kho, nhóm khách/nhà cung cấp, thuế, trung tâm chi phí và kỳ hạch toán**. Kế toán phải ký xác nhận mapping; đội kỹ thuật chỉ triển khai logic đã được duyệt.

### 9.1. Mẫu ma trận quy tắc định khoản

| Event ID | Sự kiện nguồn | Điều kiện áp dụng | Hạch toán/ảnh hưởng kỳ vọng | Người duyệt |
|---|---|---|---|---|
| EVT-GR-01 | Xác nhận nhận hàng mua | Vật tư nhập kho, số lượng hợp lệ | Tăng tồn và ghi nhận đối ứng chờ hóa đơn nếu chính sách yêu cầu | Kế toán trưởng, chủ kho |
| EVT-AP-01 | Ghi hóa đơn nhà cung cấp | Đủ điều kiện ghi nhận, match trong giới hạn | Ghi AP, xử lý GR/IR và thuế liên quan | Kế toán trưởng |
| EVT-OUT-01 | Xác nhận xuất bán | Hàng được xuất hợp lệ | Giảm tồn, ghi giá vốn đúng phương pháp | Kế toán trưởng, chủ kho |
| EVT-AR-01 | Ghi nhận doanh thu/hóa đơn | Thỏa điều kiện ghi nhận và lập hóa đơn | Phải thu, doanh thu, thuế đầu ra khi áp dụng | Chủ doanh thu/tài chính |
| EVT-PAY-01 | Thanh toán nhà cung cấp | Lệnh chi được duyệt và hạch toán | Giảm AP, giảm tiền/ngân hàng | Kế toán, người duyệt thanh toán |
| EVT-RECEIPT-01 | Thu tiền khách | Khoản thu có căn cứ, được đối trừ | Tăng tiền/ngân hàng, giảm AR | Kế toán công nợ/ngân hàng |

### 9.2. Những kiểm tra bắt buộc cho bút toán

- **Cân đối:** tổng Nợ = tổng Có theo bút toán, đúng tiền tệ và quy tắc làm tròn.
- **Tài khoản hợp lệ:** mapping đủ theo pháp nhân/loại hàng/loại sự kiện; không để tài khoản mặc định sai bản chất.
- **Kỳ hạch toán:** ngày chứng từ, ngày hiệu lực, ngày ghi sổ và trạng thái khóa kỳ được xử lý rõ.
- **Truy vết nguồn:** journal ID có source document/event ID; có thể mở ngược về chứng từ phát sinh.
- **Hạn chế tạo trùng:** cùng một sự kiện không được làm phát sinh bút toán lặp khi giao diện gửi lại.
- **Đảo và sửa đúng cách:** giao dịch đã ghi sổ có lịch sử điều chỉnh/đảo theo chính sách, không bị sửa âm thầm.
- **Phê duyệt và tách nhiệm vụ:** người được cấp quyền tạo, duyệt hoặc post phù hợp ma trận phân quyền.

Một sự kiện có thể tạo **nhiều dòng bút toán**. Điều cần kiểm soát là **một lần ghi nhận kinh tế đúng**, không phải ép mỗi chứng từ chỉ có một dòng GL.

## 10. Xử lý ngoại lệ để chuỗi chứng từ không đứt gãy

Những luồng đẹp trong demo thường chỉ thể hiện một đơn, một lần giao và một hóa đơn. Thiết kế ERP thực tế phải xử lý những trường hợp sau:

| Ngoại lệ | Nguy cơ | Liên kết/bằng chứng cần giữ |
|---|---|---|
| Giao một phần, lập hóa đơn nhiều đợt | Đơn bị đóng sai hoặc ghi trùng | Dòng đơn ↔ phiếu giao ↔ dòng hóa đơn, lượng còn mở. |
| Trả hàng và hoàn tiền | Tồn, doanh thu, thuế, phải thu không cùng điều chỉnh | Chứng từ hoàn tham chiếu chứng từ gốc, bút toán điều chỉnh/đảo. |
| Hủy sau khi đã ghi sổ | Xóa giao dịch làm mất dấu kiểm toán | Quy trình đảo/chứng từ điều chỉnh có lý do và quyền duyệt. |
| Hóa đơn NCC cao hơn đơn/phiếu nhận | Ghi thừa công nợ hoặc chi phí | Matching theo ngưỡng, giữ trạng thái ngoại lệ, tuyến duyệt. |
| Sai đơn vị tính hoặc mã hàng | Lượng khớp tổng nhưng lệch tồn theo SKU | Mapping được duyệt, kiểm tra quy đổi, chặn dòng không hợp lệ. |
| Mất kết nối giữa hệ thống | Thiếu đơn, trùng đơn hoặc sai thứ tự trạng thái | Event ID, trạng thái gửi/nhận, retry an toàn và đối soát. |
| Kho xuất trước, hóa đơn lập sau kỳ | Sai kỳ giá vốn/doanh thu nếu cấu hình không phù hợp | Ngày nghiệp vụ, ngày ghi sổ, chính sách ghi nhận và xử lý cuối kỳ. |
| Thanh toán một phần/nhiều hóa đơn | Số dư công nợ không giải thích được | Bảng đối trừ hóa đơn–khoản thanh toán theo số tiền. |
| Chuyển kho hoặc hàng đang đi đường | Nhân đôi hoặc mất tồn giữa hai kho | Chứng từ chuyển và nhận, vị trí tạm, đối soát hàng đi đường. |
| Đơn vị bán/mua thuộc hai pháp nhân | Lệch số liệu liên công ty | Chứng từ đối ứng, pháp nhân, tiền tệ, đối soát và loại trừ hợp nhất nếu áp dụng. |

### Phân biệt xử lý lỗi với thay đổi nghiệp vụ

Nếu API nhận lỗi tạm thời, có thể **gửi lại chính sự kiện** với khóa chống trùng. Nếu khách tăng số lượng từ 30 lên 35 chiếc, đó là **thay đổi nghiệp vụ mới** cần được ghi theo quy tắc duyệt. Không ghi đè tùy tiện sự kiện cũ bằng giá trị mới mà mất lịch sử.

Nếu cùng một dòng chứng từ được truyền hai lần, hệ thống đích phải nhận diện khóa sự kiện, trạng thái và tác động đã hạch toán. Cơ chế chống trùng hiệu quả thường cần cả **khóa idempotency, kiểm tra xử lý trước đó và giao dịch ghi nhận nhất quán**; chỉ dựa vào giao diện hiển thị “đã gửi” là không đủ.

## 11. Tích hợp và truy vết khi dữ liệu nằm ngoài ERP

Không phải mọi hệ thống đều nằm trong một nền tảng. ERP có thể kết nối POS, thương mại điện tử, WMS, ngân hàng, dịch vụ hóa đơn hoặc BI. Khi có tích hợp, phải kiểm soát **hợp đồng dữ liệu và vòng đời sự kiện**.

### 11.1. Mẫu thông tin một interface

| Trường | Ví dụ |
|---|---|
| Interface ID | INT-ORD-01 |
| Nguồn → đích | Kênh bán hàng → ERP |
| Đối tượng | Đơn bán, dòng hàng, khách, mã khuyến mại, trạng thái |
| Khóa giao dịch | Source system + legal entity + external order ID + line ID |
| Mapping | Mã khách, SKU, UoM, giá, tiền tệ, thuế, thời điểm, version |
| Cách truyền | API/event/file; lịch và giới hạn khối lượng |
| Trạng thái | Nhận, hợp lệ, chờ xử lý, ghi nhận, lỗi có thể thử lại, lỗi nghiệp vụ |
| Phát hiện trùng | Khóa idempotency và bảng liên kết external ↔ ERP ID |
| Đối soát | Số đơn, số dòng, tổng giá trị, trạng thái nguồn–đích theo kỳ |
| Xử lý lỗi | Hàng đợi lỗi, người phụ trách, thời hạn và phương thức sửa/gửi lại |
| Bảo mật | Tài khoản dịch vụ, quyền tối thiểu, ghi log có bảo vệ dữ liệu nhạy cảm |

### 11.2. Không đảm bảo “exactly once” chỉ bằng cách gửi một lần

Ví dụ API gửi đơn đã lưu vào ERP nhưng phản hồi về hệ thống nguồn bị timeout. Nếu hệ thống nguồn gửi lại, ERP có nguy cơ tạo đơn thứ hai. Một thiết kế thực tế cần xác định:

1. **Định danh ngoài và khóa idempotency** tồn tại đủ lâu theo cửa sổ retry.
2. **Kết quả xử lý được lưu** để truy vấn lại khi phản hồi thất lạc.
3. **Tác động nghiệp vụ/ghi sổ được thực thi một lần** theo quy tắc giao dịch.
4. **Giám sát và đối soát định kỳ** phát hiện bản ghi thiếu, trùng, mắc lỗi.
5. **Hàng đợi ngoại lệ** cho phép sửa mapping và xử lý lại có kiểm soát.

Đồng bộ theo lô cũng cần biết **điểm chốt, bản cuối cùng, thời gian dữ liệu trễ và quy tắc cập nhật sau khi một bên đã ghi sổ**. Đồng bộ “gần thời gian thực” không thể chứng minh bằng lời giới thiệu; cần đo và thiết kế tiêu chí chấp nhận.

### 11.3. Xử lý thứ tự và phiên bản

Nếu hệ thống nguồn phát sự kiện “đơn đã hủy” rồi hệ thống đích nhận lại sự kiện “đơn đã tạo” cũ sau đó, trạng thái cuối có thể bị sai. Cần dùng version/sequence, dấu thời gian có quy tắc rõ, trạng thái hợp lệ và truy vấn nguồn khi cần. Đồng thời phân biệt **thời gian sự kiện xảy ra** với **thời gian ERP xử lý** để xử lý kỳ kế toán đúng.

## 12. Đối soát giữa chứng từ, kho, sổ phụ và GL

Đối soát phải thực hiện theo **phạm vi và điểm chốt nhất quán**. So sánh một báo cáo kho lúc 18:00 với sổ kế toán đến 23:59 rồi kết luận hệ thống sai có thể chỉ là chênh thời điểm.

### 12.1. Ma trận đối soát mẫu

| Đối tượng | Nguồn A | Nguồn B | Khóa/phép đo kiểm tra | Người xác nhận |
|---|---|---|---|---|
| Đơn bán | POS/CRM | ERP Sales | ID nguồn, số đơn, số dòng, lượng, giá trị, trạng thái | Chủ bán hàng |
| Xuất kho | ERP Sales/giao hàng | WMS/Inventory | Dòng đơn, SKU, kho, lô, lượng thực xuất | Quản lý kho |
| Hóa đơn bán | ERP Billing | AR subledger/GL | Số hóa đơn, khách, thuế, phải thu, kỳ | Kế toán công nợ |
| Hàng nhận | PO/Receiving | Inventory/GR-IR | Dòng PO, lượng nhận, giá trị, phần chưa hóa đơn | Mua hàng + kế toán |
| Hóa đơn NCC | AP Invoice | AP subledger/GL | Nhà cung cấp, số hóa đơn, số tiền, thuế, số còn mở | Kế toán phải trả |
| Hàng tồn | Inventory subledger | GL inventory | Giá trị theo kỳ, pháp nhân, kho/nhóm hàng | Kế toán + quản lý kho |
| Thu/chi ngân hàng | ERP Cash/Payments | Sao kê/GL | ID giao dịch, ngày giá trị, số tiền, hóa đơn được đối trừ | Kế toán ngân hàng |

### 12.2. Năm phép kiểm tra quan trọng

1. **Đủ giao dịch:** số lượng chứng từ và dòng nguồn = số đã nhận + số ngoại lệ có giải thích, theo phạm vi chốt.
2. **Khớp lượng:** lượng đầu kỳ + nhập − xuất ± điều chỉnh = lượng cuối kỳ; đối chiếu theo SKU, kho, đơn vị tính và nếu cần lô/serial.
3. **Khớp giá trị:** trị giá tồn sổ phụ = số dư tài khoản tồn tương ứng sau khi xử lý khoản chờ, điều chỉnh và chênh định giá hợp lệ.
4. **Khớp công nợ:** tổng chi tiết khoản phải thu/phải trả còn mở = số dư tài khoản kiểm soát AR/AP theo pháp nhân và kỳ, có giải thích các dòng chưa phân bổ.
5. **Khớp liên kết:** không có chứng từ ghi sổ quan trọng mất nguồn tham chiếu; không có sự kiện giao/nhận bị nhân đôi khi tích hợp gửi lại.

Nếu chênh lệch có thể xuất phát từ hàng đi đường, hóa đơn chưa tới, giao dịch trong hàng đợi hoặc kỳ ghi sổ khác, phải phân loại rõ nguyên nhân và trạng thái xử lý. **Không “sửa bằng bút toán tổng” để che lỗi giao dịch nguồn** khi chưa được kế toán và người chịu kiểm soát phê duyệt.

### 12.3. Bảng theo dõi chênh lệch

| ID | Phạm vi | Chênh lệch | Nguyên nhân/tình trạng | Chủ xử lý | Bằng chứng đóng |
|---|---|---|---|---|---|
| REC-01 | Kho A, SKU-A, ngày D | 10 chiếc | Có sự kiện xuất kho chưa gửi về ERP, đang điều tra log | CNTT tích hợp + kho | Đồng bộ lại an toàn và đối soát lượng |
| REC-02 | Pháp nhân A, cuối kỳ | GL tồn cao hơn sổ phụ 2.000.000 đồng | Chưa xác minh nguyên nhân | Kế toán trưởng + migration | Chi tiết đối soát được ký và retest |
| REC-03 | Công nợ khách C01 | Khoản thu chưa phân bổ 1.500.000 đồng | Thiếu tham chiếu hóa đơn | Kế toán AR | Biên bản đối trừ có chứng từ gốc |

Các số và mã trên là giả định minh họa, không phải tình trạng thực của doanh nghiệp nào. **Chênh lệch chưa giải thích** phải được ghi rõ, không tự đánh dấu đã đối soát.

## 13. Kiểm soát phân quyền và dấu vết kiểm toán

Một chuỗi chứng từ có thể kết nối đúng về mặt kỹ thuật nhưng không bảo đảm kiểm soát nếu một tài khoản có thể tạo đơn, nhận hàng, lập hóa đơn và tự duyệt thanh toán mà không được xem xét.

Những điểm cần thiết kế:

- **Vai trò theo công việc:** bán hàng tạo đơn, kho xác nhận xuất, kế toán duyệt ghi sổ và bộ phận ngân quỹ thực hiện thanh toán theo phân quyền được duyệt.
- **Phân tách nhiệm vụ (SoD):** xác định tổ hợp quyền xung đột, ví dụ tạo/sửa tài khoản ngân hàng nhà cung cấp và phê duyệt thanh toán cho cùng đối tượng.
- **Quyền chỉnh sửa sau ghi sổ:** giao dịch đã post phải tuân quy trình điều chỉnh/đảo; có lý do và người phê duyệt.
- **Audit trail:** ai thay đổi dữ liệu chủ, sửa số lượng/giá, thay đổi tài khoản, phê duyệt hay hủy chứng từ, vào lúc nào và bằng quyền gì.
- **Tài khoản tích hợp:** có định danh riêng, quyền tối thiểu, giám sát, xoay vòng thông tin xác thực và log không chứa bí mật.
- **Kiểm soát kỳ kế toán:** tránh ghi lùi ngày hoặc ghi kỳ đã khóa trái quyền; ngoại lệ phải có phê duyệt.

Trong UAT, cần có các ca **quyền bị từ chối**, không chỉ ca thao tác thành công. Ví dụ, người bán không được tự post điều chỉnh tồn hoặc xóa hóa đơn đã ghi sổ; người tạo nhà cung cấp không tự đổi tài khoản nhận tiền rồi duyệt thanh toán nếu vi phạm chính sách.

## 14. Di chuyển dữ liệu và chuyển đổi hệ thống phải giữ chuỗi liên kết

Khi chuyển từ hệ thống cũ sang ERP mới, dữ liệu không chỉ gồm số dư đầu kỳ. Doanh nghiệp còn có các **giao dịch mở**, chứng từ cần truy cứu và quan hệ mã nguồn–mã đích.

### 14.1. Phân nhóm dữ liệu migration

| Nhóm | Ví dụ | Kiểm tra cần có |
|---|---|---|
| Dữ liệu chủ | Khách, NCC, vật tư, kho, tài khoản, trung tâm chi phí | Mã duy nhất, thuộc tính bắt buộc, quyền chủ sở hữu, mapping |
| Số dư và tồn đầu kỳ | Hàng theo SKU/kho, công nợ AR/AP, tài khoản GL, tài sản | Đối soát lượng và giá trị; số dư chi tiết với tài khoản kiểm soát |
| Chứng từ còn mở | PO chưa nhận đủ, SO chưa giao đủ, hóa đơn chưa thanh toán, giao dịch đang chuyển | Khóa nguồn–đích, dòng còn mở, trạng thái, lượng/giá trị |
| Dữ liệu lịch sử | Hóa đơn và chứng từ đã đóng cần tra cứu | Quyền tra cứu, mức chi tiết, nghĩa vụ lưu trữ, tính toàn vẹn |
| Tham chiếu tích hợp | External ID, ID đơn cũ, mapping của WMS/POS | Không trùng, truy vết được giao dịch đi qua thời điểm cutover |

### 14.2. Nguy cơ nhân đôi và mất chứng từ

Giả sử tại ngày chuyển đổi, đơn bán SO-OLD-77 đã giao 20/50 chiếc. Nếu ERP mới nhận nguyên đơn 50 chiếc ở trạng thái “chưa giao”, kho có thể giao thêm sai **20 chiếc**. Ngược lại, nếu chỉ tải trạng thái “đã giao” mà không có phần **30 chiếc còn mở**, đơn có thể bị đóng nhầm. Cần xác định chính xác **đã đặt – đã giao – đã lập hóa đơn – còn phải thực hiện** theo từng dòng.

Nếu đã mang các khoản công nợ còn mở vào AR/AP, không tự cộng thêm lại số dư tương đương vào tài khoản GL theo cách tạo **double counting**. Quy trình nạp và đối soát phải xác định số dư kiểm soát được tạo từ đâu, làm sao khớp sổ phụ và sổ cái.

### 14.3. Bằng chứng sẵn sàng cutover

1. Bản trích xuất nguồn có ngày/giờ khóa và số kiểm soát.
2. Danh mục mã đã mapping, xử lý mã trùng và số bản ghi không tải được.
3. Kết quả nạp ERP mới và báo cáo sai lệch theo từng nhóm dữ liệu.
4. Đối soát lượng/giá trị tồn, AR/AP chi tiết, GL và chứng từ mở, được chủ dữ liệu/kế toán ký.
5. Kiểm tra giao dịch tiếp tục chạy sau cutover mà không tái nhập giao dịch đã hoàn thành ở hệ thống cũ.
6. Kết quả diễn tập, kế hoạch dừng/chuyển hướng, sao lưu/khôi phục, hỗ trợ và người có quyền quyết định go/no-go.

Mọi chênh lệch quan trọng phải có **mã, nguyên nhân, chủ xử lý và quyết định của người có thẩm quyền**; kết quả “import thành công” là cần thiết nhưng chưa chứng minh dữ liệu sẵn sàng vận hành.

## 15. Kiểm thử liên phòng ban: không chỉ kiểm tra màn hình

### 15.1. Truy vết từ yêu cầu đến chứng từ và bút toán

~~~text
Yêu cầu BG-01: Không nhập trùng đơn giữa kênh bán và ERP
  -> REQ-17: Đồng bộ đơn theo external ID và line ID
    -> INT-05: API + idempotency key + xử lý retry
      -> SIT-12: Timeout sau khi ERP đã nhận, gửi lại không tạo trùng
      -> UAT-08: Đơn 30 chiếc, giao 20 rồi giao 10, một hóa đơn
        -> EV-08A: Hai phiếu giao tham chiếu đúng đơn và dòng
        -> EV-08B: Tổng lượng xuất đúng 30, tồn kho và giá vốn khớp
        -> EV-08C: Hóa đơn/AR/GL không trùng, có chứng từ nguồn
~~~

Các mã trên chỉ minh họa cách liên kết bằng chứng. Mọi ca thử cần nêu dữ liệu đầu vào, phiên bản giải pháp, người chạy, kết quả kỳ vọng/thực tế và mã lỗi nếu chưa đạt.

### 15.2. Ma trận SIT/UAT mẫu

| Ca thử | Vai trò và luồng | Kiểm tra chứng từ | Kiểm tra dữ liệu chủ và GL |
|---|---|---|---|
| TC-01 – Mua đủ | Mua hàng → kho → AP | PO 100, nhận 100, hóa đơn 100, không còn phần nhận mở | Mã hàng, NCC đúng; GR/IR về 0; AP và tồn khớp. |
| TC-02 – Mua từng phần | Mua hàng → kho → AP | PO 100, nhận 60 rồi 40, hóa đơn 80 | Đã nhận 100, đã hóa đơn 80, phần GR/IR còn mở theo thiết kế. |
| TC-03 – Bán và giao từng phần | Sales → kho → AR | SO 30, giao 20+10, hóa đơn theo chính sách | Tồn giảm 30, giá vốn chính xác, không ghi trùng doanh thu. |
| TC-04 – Trả hàng | Sales → kho → AR/GL | Phiếu trả và chứng từ điều chỉnh tham chiếu nguồn | Lượng, tiền, thuế và công nợ điều chỉnh theo quy tắc. |
| TC-05 – Đồng bộ lỗi | Kênh ngoài → ERP | Gửi lại cùng external ID sau timeout | Chỉ một giao dịch và một tác động ghi sổ; log lỗi đầy đủ. |
| TC-06 – Sai mã/UoM | CRM → ERP → WMS | Đơn chứa mã chưa ánh xạ hoặc đơn vị không hợp lệ | Chặn hợp lệ, không tự quy đổi, có đường xử lý lỗi. |
| TC-07 – Khóa kỳ | Kho → GL | Xuất hàng khi kỳ đã khóa | Xử lý theo kiểm soát thời điểm ghi sổ; không ghi lùi trái phép. |
| TC-08 – Quyền nhạy cảm | Mua hàng → AP → thanh toán | Người tạo NCC cố tự duyệt chi trả | Kiểm soát SoD thực thi, ghi log và hướng dẫn ngoại lệ. |
| TC-09 – Cutover | Hệ cũ → ERP | Di chuyển đơn 50 đã giao 20 còn mở 30 | Giao tiếp 30, không nhân đôi 20 đã xuất; AR/GL không nhân đôi. |

**SIT** kiểm tra tích hợp và luồng kỹ thuật; **UAT** xác nhận quy trình nghiệp vụ đúng, dễ vận hành và kiểm soát. Với ca ảnh hưởng bút toán, kế toán phải kiểm tra **đúng tài khoản, kỳ, tiền tệ, tổng Nợ–Có, nguồn tham chiếu và sổ phụ** chứ không chỉ xác nhận “hóa đơn đã hiện lên màn hình”.

### 15.3. Tiêu chí chấp nhận minh họa

- 100% luồng nghiệp vụ **trọng yếu** được thực thi với dữ liệu hợp lệ và kết quả kỳ vọng; định nghĩa “trọng yếu” được phê duyệt trước.
- Các trường hợp giao một phần, trả hàng, gửi lại tích hợp, sai mã và hủy/đảo được thử theo phạm vi.
- Không còn lỗi ghi trùng bút toán hoặc sai lệch công nợ/tồn **chưa giải thích** ở các ca trọng yếu.
- Báo cáo đối soát source–destination và subledger–GL được chủ nghiệp vụ/kế toán xác nhận.
- Có bằng chứng quyền và audit trail theo ma trận đã duyệt.

Các ngưỡng trên chỉ là **mẫu xây dựng cổng nghiệm thu**, phải được điều chỉnh theo loại giao dịch, mức rủi ro và chính sách của dự án. Không chấp nhận tự hạ ngưỡng vào cuối UAT để giữ lịch go-live.

## 16. Bộ chỉ số theo dõi sau triển khai

Sau go-live, doanh nghiệp nên giám sát cả **độ đúng của chuỗi** lẫn **hiệu quả vận hành**.

| Chỉ số | Công thức/nguồn | Ý nghĩa |
|---|---|---|
| Tỷ lệ chứng từ nguồn có liên kết đích hợp lệ | Số chứng từ thuộc phạm vi có ID liên kết đầy đủ / tổng chứng từ hợp lệ × 100% | Độ đầy đủ truy vết giữa các phân hệ. |
| Tỷ lệ sự kiện tích hợp lỗi | Số sự kiện thất bại hoặc ở hàng đợi lỗi / tổng sự kiện gửi × 100% | Chất lượng giao diện và nhu cầu xử lý ngoại lệ. |
| Số giao dịch trùng sau retry | Đếm theo external/event ID và nghiệp vụ duy nhất | Phát hiện thiếu idempotency. |
| Tỷ lệ đơn giao/nhận bị chênh số lượng | Số đơn/dòng chênh chưa giải thích / tổng đơn/dòng thuộc phạm vi × 100% | Độ chính xác quy trình nguồn. |
| Giá trị chênh sổ phụ–GL chưa giải thích | Tổng giá trị chênh hợp lệ theo tài khoản, pháp nhân, kỳ | Độ tin cậy của số liệu kế toán. |
| Thời gian xử lý lỗi tích hợp (P90) | 90% sự cố được xử lý trong khoảng thời gian này | Năng lực hỗ trợ và ảnh hưởng người dùng. |
| Tỷ lệ đơn cần nhập lại | Số đơn có thao tác nhập tay trùng dữ liệu nguồn / tổng đơn hợp lệ × 100% | Hiệu quả phối hợp và giảm thao tác thừa. |

KPI cần có phạm vi, kỳ đo, loại trừ, baseline, mục tiêu, chủ nghiệp vụ và nguồn truy vết. Ví dụ, số lỗi tích hợp giảm không chắc là tốt nếu giao diện đã dừng gửi giao dịch; cần đọc đồng thời **số lượng giao dịch thành công và tồn đọng**.

## 17. Tình huống tổng hợp có số liệu và cách tự kiểm tra

**Toàn bộ số liệu dưới đây là giả định cho học tập.** Doanh nghiệp mua 100 chiếc SKU-A, giá chưa thuế 200.000 đồng/chiếc; đã nhận hàng và ghi hóa đơn nhà cung cấp. Sau đó bán và giao 30 chiếc cho một khách với giá chưa thuế 350.000 đồng/chiếc. Thuế suất mô phỏng 10% cho cả hai chiều và được giả định ghi nhận riêng; không có chiết khấu, phí phát sinh, trả hàng, chênh giá hoặc thanh toán.

### 17.1. Dãy chứng từ và kết quả kỳ vọng

| Thứ tự | Chứng từ | Nghiệp vụ | Dữ liệu cần liên kết |
|---|---|---|---|
| 1 | PO-1001 | Đặt mua 100 SKU-A | NCC, SKU, đơn vị tính, giá, kho và pháp nhân |
| 2 | GR-2001 | Nhận 100 SKU-A | Dòng PO-1001, kho, giá trị 20.000.000 |
| 3 | AP-3001 | Hóa đơn NCC 22.000.000 gồm thuế | GR-2001, NCC, số hóa đơn, công nợ |
| 4 | SO-6001 | Đơn khách 30 SKU-A | Khách, SKU, giá 350.000, điều kiện bán |
| 5 | OUT-4001 | Giao 30 SKU-A | Dòng SO-6001, kho, giá vốn 6.000.000 |
| 6 | AR-5001 | Hóa đơn bán 11.550.000 gồm thuế | OUT-4001 hoặc SO-6001 theo quy tắc, khách, AR |

### 17.2. Kiểm tra kho và sổ cái

| Chỉ tiêu | Giá trị kỳ vọng theo giả định |
|---|---:|
| Nhập kho | 100 chiếc / 20.000.000 đồng |
| Xuất kho | 30 chiếc / 6.000.000 đồng giá vốn |
| **Tồn cuối** | **70 chiếc / 14.000.000 đồng** |
| Phải trả nhà cung cấp chưa thanh toán | 22.000.000 đồng |
| Phải thu khách hàng chưa thanh toán | 11.550.000 đồng |
| Doanh thu chưa thuế | 10.500.000 đồng |
| Giá vốn hàng đã bán | 6.000.000 đồng |
| Lợi nhuận gộp trước chi phí khác | 4.500.000 đồng |
| Thuế đầu vào minh họa | 2.000.000 đồng |
| Thuế đầu ra minh họa | 1.050.000 đồng |

Một cách tự kiểm tra bút toán:

- Phiếu nhận: **Nợ tồn 20.000.000 = Có GR/IR 20.000.000**.
- Hóa đơn NCC: **Nợ GR/IR 20.000.000 + Nợ thuế đầu vào 2.000.000 = Có AP 22.000.000**.
- Phiếu xuất: **Nợ giá vốn 6.000.000 = Có tồn 6.000.000**.
- Hóa đơn bán: **Nợ AR 11.550.000 = Có doanh thu 10.500.000 + Có thuế đầu ra 1.050.000**.

Tổng ghi Nợ và Có đều bằng nhau ở từng sự kiện; GR/IR không còn số dư; tồn kho thuần tăng 14.000.000; AR/AP phản ánh số chưa thanh toán. **Không suy ra ngay số thuế phải nộp từ chênh lệch hai dòng thuế ví dụ**, vì điều kiện khấu trừ và nghĩa vụ thực tế còn phụ thuộc quy định và nhiều giao dịch khác.

### 17.3. Ba lỗi giả định cần phân tích

1. **WMS ghi xuất 30 chiếc, ERP nhận hai sự kiện OUT-4001 giống nhau:** nếu ghi giá vốn 12.000.000 và tồn 40 chiếc, lỗi là ghi trùng. Kiểm tra external ID, idempotency, log và các bút toán rồi sửa/đảo theo chính sách.
2. **Mã SKU-A trên CRM tính hộp, WMS tính chiếc:** nếu thiếu tỷ lệ quy đổi thì số lượng có thể sai gấp nhiều lần. Xác minh mapping master data và áp dụng đúng tại thời điểm hiệu lực.
3. **AP-3001 đã có nhưng GR/IR vẫn 20.000.000:** cần kiểm tra hóa đơn chưa đối chiếu phiếu nhận, mapping tài khoản hoặc trạng thái post; không tự bút toán bù trước khi tìm nguyên nhân.

Với mỗi lỗi, nêu **chứng từ gốc → bản ghi đích → bút toán chịu tác động → nguồn sai lệch → người sửa và người xác nhận → bằng chứng retest**.

## 18. Bài tập vận dụng

**Dữ kiện giả định:** Một đơn mua PO-88 đặt **150 chiếc vật tư M**, giá **120.000 đồng/chiếc** chưa thuế. Kho nhận đợt một **90 chiếc** và đợt hai **40 chiếc**; còn **20 chiếc chưa nhận**. Nhà cung cấp gửi hóa đơn cho **100 chiếc** với đơn giá đúng như PO, giả sử thuế mô phỏng 10%. ERP áp dụng kê khai thường xuyên và GR/IR như ở ví dụ trước. Tất cả chứng từ thuộc cùng pháp nhân và cùng kỳ, không có chênh tỷ giá hoặc chi phí phụ.

**Yêu cầu:**

1. Vẽ quan hệ ở mức dòng giữa PO-88, hai phiếu nhận và hóa đơn nhà cung cấp; xác định số đặt, đã nhận, đã hóa đơn và còn mở.
2. Tính số lượng đã nhận chưa có hóa đơn và giá trị GR/IR tương ứng theo giá giả định.
3. Nếu hóa đơn 100 chiếc được phép đối chiếu với các phiếu nhận và đã post, xác định tổng phải trả gồm thuế minh họa, tổng giá trị tồn đã nhận và số dư GR/IR còn lại.
4. Chỉ ra ba dữ liệu chủ và ba khóa tham chiếu phải có để đối soát chính xác.
5. Đề xuất hai ca kiểm thử lỗi: hóa đơn vượt lượng đã nhận; một sự kiện phiếu nhận bị gửi lại sau timeout.

### Tự đối chiếu

- Đã đặt **150**, đã nhận **90 + 40 = 130**, đã lập hóa đơn **100**, chưa nhận **20**, đã nhận chưa được lập hóa đơn **30 chiếc**, giả định đối chiếu dòng cho phép.
- Giá trị hàng đã nhận: 130 × 120.000 = **15.600.000 đồng**.
- Hóa đơn chưa thuế: 100 × 120.000 = **12.000.000 đồng**; thuế 10% = **1.200.000 đồng**; phải trả = **13.200.000 đồng**.
- Số dư GR/IR sau khi hóa đơn đã được post và đối chiếu: 15.600.000 − 12.000.000 = **3.600.000 đồng**, đại diện **30 chiếc đã nhận chưa hóa đơn** trong giả định đơn giản.
- Dữ liệu chủ có thể gồm NCC, vật tư, đơn vị tính, kho, nhóm định giá, mã thuế và pháp nhân. Khóa quan trọng gồm **PO/line ID, GR/line ID, AP invoice/line ID** cùng quan hệ đối chiếu.
- Ca lỗi “hóa đơn 160 chiếc khi mới nhận 130” phải bị giữ để xử lý theo giới hạn đã cấu hình; ca “gửi lại GR 40 chiếc” không được làm thành 170 chiếc đã nhận hoặc nhân đôi bút toán.

Không lấy kết quả tính này làm quy tắc cho hóa đơn dịch vụ, hàng gửi bán hay mô hình kế toán không dùng GR/IR; doanh nghiệp phải xác định nghiệp vụ và chính sách phù hợp khi cấu hình.

## 19. Tài liệu và điều kiện bàn giao của hạng mục liên kết xuyên phân hệ

Bộ tài liệu cần có trong triển khai ERP:

| Tài liệu/bằng chứng | Mục đích và người xác nhận |
|---|---|
| Sơ đồ as-is/to-be đầu–cuối | Làm rõ quy trình và điểm bàn giao; chủ quy trình liên phòng ban ký. |
| Danh mục dữ liệu chủ và bảng mapping | Nêu nguồn có thẩm quyền, khóa, đơn vị, phiên bản; chủ dữ liệu ký. |
| Ma trận chứng từ, trạng thái và liên kết | Định nghĩa document ID, line ID, phần còn mở, đảo/điều chỉnh; nghiệp vụ + CNTT xác nhận. |
| Ma trận quy tắc định khoản | Sự kiện, điều kiện, tài khoản, kỳ, thuế, trung tâm chi phí; kế toán ký. |
| Interface spec và kiểm soát lỗi | API/file, schema, idempotency, retry, đối soát, bảo mật; kiến trúc/tích hợp ký. |
| Ma trận phân quyền và SoD | Vai trò, quyền duyệt, điều chỉnh và log; chủ kiểm soát xác nhận. |
| Migration mapping và đối soát cutover | Số dư, tồn, giao dịch mở, ID cũ–mới, kết quả trước/sau; chủ dữ liệu và kế toán ký. |
| Kịch bản SIT/UAT và kết quả | Kiểm thử cả giao dịch thường, từng phần, hoàn/hủy và lỗi; chủ nghiệp vụ nghiệm thu. |
| Runbook vận hành và bảng giám sát | Cách tìm lỗi, đối soát, gửi lại, khôi phục và leo thang; đội vận hành tiếp nhận. |

### Checklist nghiệm thu liên kết dữ liệu – chứng từ – bút toán

- [ ] Có thể truy từ chứng từ nguồn đến chứng từ đích, sổ phụ và GL, rồi truy ngược lại.
- [ ] ID nguồn/đích, pháp nhân, loại chứng từ và dòng được định nghĩa, chống nhầm số trùng.
- [ ] Dữ liệu chủ có nguồn có thẩm quyền, mapping được duyệt và quy tắc ngày hiệu lực.
- [ ] Giao từng phần, hóa đơn từng phần, thanh toán từng phần và giao dịch còn mở được tính đúng.
- [ ] Trả hàng, hủy, đảo, khóa kỳ và lỗi đồng bộ có quy trình có thể kiểm thử.
- [ ] Quy tắc định khoản cân Nợ–Có, đúng tài khoản/kỳ theo chính sách được kế toán duyệt.
- [ ] Không tạo chứng từ hoặc bút toán trùng khi API/file được gửi lại.
- [ ] Tồn kho theo số lượng và giá trị khớp sổ phụ với GL trong phạm vi đối soát.
- [ ] Số dư AR/AP chi tiết khớp tài khoản kiểm soát, các khoản chưa phân bổ có chủ xử lý.
- [ ] Quyền, phân tách nhiệm vụ, nhật ký và phê duyệt thay đổi được kiểm chứng.
- [ ] Migration giữ được phần còn mở và tham chiếu giữa hệ thống cũ–mới, không ghi số dư hai lần.
- [ ] SIT/UAT có đủ ca đầu–cuối và bằng chứng; hỗ trợ vận hành biết tìm giao dịch lỗi và đóng chênh lệch.

**Kết quả cần đạt** là một chuỗi ERP nhất quán và kiểm chứng được: **dữ liệu chủ xác định đúng đối tượng; chứng từ ghi nhận đúng sự kiện và quan hệ; bút toán phản ánh đúng tác động tài chính; người dùng có thể truy vết, đối soát và xử lý ngoại lệ**. Khi ba lớp này liên kết tốt, doanh nghiệp có cơ sở nghiệm thu liên phòng ban và vận hành ERP với dữ liệu đáng tin cậy.
