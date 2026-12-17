# Kiểm chứng tỷ giá áp dụng theo loại chỉ tiêu và truy nguyên chênh lệch quy đổi

> **Chương:** Báo cáo tập đoàn  
> **Phạm vi:** SAP_FUNCTIONAL — cấu hình và kiểm chứng nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Bài học tập trung vào quy đổi tiền tệ khi lập báo cáo hợp nhất trên SAP S/4HANA Group Reporting.

## 1. Mục tiêu học tập và vấn đề cần giải quyết

Sau bài này, người học có thể:

1. Giải thích vì sao **tài sản/nợ phải trả**, **doanh thu/chi phí**, **vốn chủ sở hữu** và **số dư chuyển từ năm trước** có thể dùng **cơ sở quy đổi khác nhau**, theo chính sách hợp nhất và phương pháp currency translation được cấu hình.
2. Kiểm tra đầy đủ bộ khóa **consolidation unit, version, fiscal year/period, local currency, group currency, FS item, movement/subitem, translation method, rate type, key date**.
3. Tính lại các số tiền sau quy đổi bằng tỷ giá và quy ước báo giá cụ thể; phát hiện nhầm chiều nhân/chia, loại tỷ giá, ngày, hệ số chuyển đổi hoặc phạm vi chỉ tiêu.
4. Phân biệt **chênh lệch chuyển đổi báo cáo hợp nhất** (*currency translation difference/CTA*) với **lãi lỗ tỷ giá giao dịch** đã hạch toán tại công ty thành viên và với sai lệch do làm tròn, mapping hoặc thiếu dữ liệu.
5. Truy vết từ số liệu công ty thành viên sang báo cáo tập đoàn và chứng từ điều chỉnh Group Reporting, lập biên bản giải thích khoản chênh lệch có thể kiểm toán.

Ví dụ: một công ty thành viên báo cáo bằng VND, tập đoàn lập báo cáo bằng USD. Doanh thu của tháng có thể được quy đổi theo tỷ giá bình quân của kỳ; tiền mặt và công nợ cuối kỳ theo tỷ giá tại ngày cuối kỳ; vốn góp theo tỷ giá của giao dịch vốn hoặc cơ sở lịch sử được chính sách yêu cầu. Nếu dùng **một tỷ giá cuối kỳ cho tất cả FS item**, báo cáo có thể vẫn cân đối sau khi hệ thống ghi chênh lệch quy đổi, nhưng **doanh thu, lợi nhuận và dự trữ quy đổi đều có nguy cơ sai**.

Tên task, tên field, cách xác định tỷ giá, loại posting và ứng dụng Fiori thay đổi theo phiên bản SAP, thiết kế consolidation version, phương pháp quy đổi và chính sách kế toán của doanh nghiệp. Các tên FS item, loại tỷ giá, số liệu và kết quả minh họa dưới đây **là dữ liệu học tập**, không phải cấu hình mặc định cho mọi tenant SAP.

## 2. Kiến trúc dữ liệu của bài toán quy đổi

Một luồng báo cáo tập đoàn được đơn giản hóa:

~~~mermaid
flowchart LR
    A[Chứng từ FI CO MM SD PP] --> B[Số liệu công ty thành viên và mapping FS item]
    B --> C[Reported data theo unit version period]
    C --> D[Currency translation theo method và rates]
    D --> E[Group currency data và translation differences]
    E --> F[Validation và các bước consolidation]
    F --> G[Báo cáo tập đoàn]
~~~

**Các khái niệm tiền tệ cần tách riêng:**

| Khái niệm | Ý nghĩa trong kiểm chứng | Lỗi khi nhầm |
|---|---|---|
| **Transaction currency** | Đồng tiền giao dịch ban đầu, chẳng hạn hóa đơn USD của công ty hạch toán VND | Nhầm với đồng tiền báo cáo cần chuyển ở Group Reporting |
| **Local currency / reporting currency nguồn** | Đồng tiền dùng cho giá trị báo cáo của consolidation unit theo cấu hình | Lấy nhầm một currency field khác trong sổ hoặc dữ liệu upload |
| **Group currency** | Đồng tiền dùng để trình bày số liệu tập đoàn trong version/phạm vi đang xét | So sánh số lượng VND với USD mà không quy đổi |
| **Functional currency** | Khái niệm kế toán phản ánh môi trường kinh tế hoạt động chủ yếu; cần kiểm theo chính sách kế toán | Mặc nhiên coi mọi công ty tại Việt Nam đều có cùng tiền tệ chức năng hoặc trùng local currency hệ thống |
| **Currency translation method** | Quy tắc lựa chọn cơ sở tỷ giá, xử lý số dư, biến động và chênh lệch quy đổi | Dùng tỷ giá theo cảm nhận của người kiểm tra thay vì method được gán |
| **Exchange rate type / rate** | Loại tỷ giá và giá trị tỷ giá có hiệu lực theo nguồn dữ liệu, ngày/kỳ và chiều tiền tệ | Dùng nhầm tỷ giá spot cho báo cáo cần tỷ giá bình quân |
| **FS item** | Financial statement item trong Group Reporting, nơi số liệu được phân loại và có thuộc tính sử dụng trong quy đổi/báo cáo | Quy tắc quy đổi áp vào G/L account gốc mà bỏ qua mapping FS item |
| **Subitem / movement** | Chi tiết biến động, chẳng hạn số dư đầu kỳ, tăng/giảm, chuyển loại hoặc phát sinh theo phương án báo cáo | Quy đổi toàn bộ số dư theo một tỷ giá, làm mất cơ sở lịch sử |

Thông thường, số liệu được thu thập từ đơn vị hợp nhất (*consolidation unit*) ở kỳ và phiên bản xác định; quá trình quy đổi tạo số liệu group currency và chênh lệch quy đổi theo phương pháp đã cấu hình. Sau đó còn có các bước đối chiếu, loại trừ nội bộ, tái phân loại và các điều chỉnh hợp nhất. **Bảng cân đối sau currency translation không chứng minh các bước consolidation tiếp theo đã hoàn tất.**

## 3. Kiểm tra tỷ giá theo loại chỉ tiêu

### 3.1. Phân loại phổ biến và điều kiện áp dụng

| Nhóm FS item | Cơ sở tỷ giá thường gặp | Điều phải xác minh trước khi chấp nhận |
|---|---|---|
| **Tài sản cuối kỳ**: tiền, phải thu, tồn kho, tài sản cố định | **Closing rate** tại thời điểm báo cáo, theo chính sách tương ứng | Có phải số dư cần quy đổi tại ngày cuối kỳ không? Đơn vị, valuation và movement nào được tính? |
| **Nợ phải trả cuối kỳ**: phải trả, vay, dự phòng | **Closing rate** | Số dư cuối kỳ hay dòng biến động? Có số liệu đã tái phân loại hoặc điều chỉnh sau báo cáo không? |
| **Doanh thu, chi phí trong kỳ** | **Average rate** hoặc tỷ giá giao dịch; sử dụng bình quân khi chính sách cho phép | Bình quân theo tháng, bình quân trọng số hoặc quy tắc khác? Số nguồn là phát sinh kỳ hay lũy kế YTD? |
| **Vốn góp, biến động vốn có tính lịch sử** | **Historical rate** theo thời điểm hình thành/biến động vốn | Có lưu lịch sử theo tranche/movement không? Có giao dịch vốn trong kỳ cần tỷ giá riêng không? |
| **Lợi nhuận giữ lại đầu kỳ** | **Số dư group currency mang sang từ kỳ/năm trước đã kiểm chứng** theo logic rollforward | Có thực sự được carry forward, hay ai đó đã tự lấy số dư local chia tỷ giá cuối kỳ năm nay? |
| **Lợi nhuận kỳ hiện tại** | Phải khớp với **kết quả P&L sau quy đổi**, theo cách xác định net income của method | Có đang dịch P&L theo một cơ sở nhưng lấy net income ở B/S theo cơ sở khác không? |
| **Biến động tài sản/nợ theo movement** | Có thể sử dụng tỷ giá phát sinh, bình quân, lịch sử hoặc công thức đặc thù | Cần đọc translation key/method của movement thay vì mặc nhiên lấy closing cho mọi dòng |
| **Chỉ tiêu chênh lệch quy đổi (CTA)** | Theo quy tắc cân đối/điều chỉnh của phương pháp | Đã xác định đúng nơi ghi, sign, đối tượng và posting chưa? Có đang che lỗi mapping/rate không? |

Đây là **các mô hình thường gặp**, không phải bảng mapping cứng của SAP. Quyết định thực tế đến từ **chính sách kế toán tập đoàn**, currency translation method và cấu hình áp dụng cho loại chỉ tiêu, FS item, subitem/movement và consolidation unit. Một doanh nghiệp có thể sử dụng các translation key hoặc logic riêng cho từng dòng; cần lấy đúng phương pháp đang chạy.

### 3.2. Bốn câu hỏi quyết định tỷ giá

Đối với từng FS item, hỏi theo thứ tự:

1. **Số nguồn là số dư hay phát sinh?** Một số dư cuối kỳ và một khoản tăng trong kỳ có thể có cơ sở tỷ giá khác nhau.
2. **Đang áp dụng method nào?** Xác minh method theo consolidation unit, version, period và các điều kiện chi phối; kiểm translation key, rate category/type hoặc nguyên tắc trong method.
3. **Ngày/kỳ lấy tỷ giá là gì?** Closing rate ngày 30/11, bình quân tháng 11, tỷ giá giao dịch cụ thể hay giá trị carryforward đã tính từ trước?
4. **Tỷ giá được niêm yết theo chiều nào?** Ví dụ VND cho 1 USD hay USD cho 1 VND; có exchange ratio/translation factor và số chữ số thập phân đặc biệt không?

Một dòng FS item tên “Cash” có thể được map từ nhiều G/L account. Người kiểm tra cần phân loại theo **FS item và movement được Group Reporting thực sự xử lý**, không suy từ tên tài khoản địa phương. Việc một khoản là monetary item trong kế toán công ty thành viên cũng không đồng nghĩa mọi số dư đã được quy đổi vào báo cáo tập đoàn.

## 4. Chuẩn bị dữ liệu và kiểm soát nguồn tỷ giá

Chốt một tập dữ liệu duy nhất trước khi so sánh:

| Trường | Ví dụ ghi trong biên bản | Vì sao cần thiết |
|---|---|---|
| Consolidation group/unit | GROUP-A / UNIT-VN01 | Phạm vi tập đoàn và đơn vị báo cáo |
| Consolidation version | ACTUAL-2026 (mã học tập) | Version khác có thể dùng logic hoặc dữ liệu khác |
| Fiscal year/period | 2026/11 | Chốt tỷ giá theo thời gian và năm tài chính |
| Currency pair | VND → USD | Nguồn/đích và chiều quotation |
| Translation method | METHOD-01 (mã học tập) | Bảo đảm chọn cùng rule đã chạy |
| FS item/subitem | FS-CASH / closing movement | Xác định thuộc tính nguồn và đích |
| Rate category/type | CLOSING / AVERAGE / HIST (ký hiệu học tập) | Không nhầm với mã rate type cụ thể của hệ thống |
| Effective date/period | 30/11/2026 hoặc average kỳ 11/2026 | Không sử dụng rate của ngày khác |
| Rate & factor | 1 USD = 25.000 VND; ratio 1:1 giả định | Nhân hay chia và scale tiền tệ |
| Dữ liệu nguồn | Amount local, movement, posting level, import/release ID | Đối chiếu đúng tập dữ liệu đã quy đổi |
| Kết quả task | Run ID, thời gian, log, group currency amount | Truy nguyên chênh lệch sau khi run hoặc rerun |

### 4.1. Khả dụng của tỷ giá

Trong SAP, nguồn và logic tỷ giá có thể gắn với exchange rate types, cấu hình quy đổi và ứng dụng quản lý tỷ giá được cấp quyền. Các giao diện SAP GUI quen thuộc như chức năng duy trì tỷ giá FI có thể là một nguồn dữ liệu tham chiếu, nhưng **không được mặc định mọi phương pháp Group Reporting lấy trực tiếp đúng bảng/tỷ giá đó**. Cần xác minh rate source và logic ưu tiên đã cấu hình.

Đối với mỗi dòng tỷ giá dùng trong bài, kiểm tra:

- Đúng **từ loại tiền nguồn đến loại tiền đích**; có inverse rate/indirect quotation được dùng không.
- Đúng **rate type**, key date, period hoặc quy tắc average/historical.
- Đúng **validity**, ngày cập nhật và trạng thái cho kỳ đã đóng; không lẫn dữ liệu được sửa sau lần chạy đang phân tích.
- Đúng **exchange rate factors/quotation units**, ví dụ một tỷ giá niêm yết trên 100 hoặc 1.000 đơn vị chứ không phải trên 1 đơn vị.
- Quy tắc **làm tròn, số thập phân, currency decimals** và dữ liệu ở kỳ trước nếu có carryforward.
- Nếu thiếu rate và có quy tắc fallback, phải ghi rõ **tỷ giá đã thực sự được dùng**, không tự suy fallback mặc định.

Khi tỷ giá đã được cập nhật sau một lần currency translation, cần **chạy lại hoặc xác minh cơ chế cập nhật phù hợp** rồi đối chiếu run mới. Đổi tỷ giá trên master data không có nghĩa tất cả kết quả dịch đã post trước đó tự được thay đổi.

## 5. Quy trình kiểm chứng theo từng lớp

### Lớp 1 — Đối chiếu số liệu nguồn trước quy đổi

Trước tiên xác minh báo cáo local currency và mapping từ dữ liệu FI/CO hoặc nguồn upload sang FS item. Kiểm tra document reference, company code, consolidation unit, fiscal year/period, amount, debit/credit sign, subitem/movement và số dư đầu kỳ. Nếu số nguồn sai, **không dùng CTA để cân lại**.

Ví dụ, doanh thu có giá trị local currency 600 triệu VND nhưng một invoice chưa release vào Group Reporting làm reported data chỉ có 550 triệu VND. Khi đó dù áp đúng tỷ giá bình quân, group currency vẫn thiếu do nguồn dữ liệu. Đường truy vết phải quay về chứng từ nguồn và bước data release/import, không dừng ở rate.

### Lớp 2 — Xác nhận phương pháp theo đối tượng

Với từng FS item/movement, ghi **translation key hoặc rule áp dụng** cùng đối tượng báo cáo. Kiểm xem dòng đó:

- Lấy closing, average, historical hoặc tỷ giá được chỉ rõ theo giao dịch.
- Dùng **giá trị group currency đã carry forward**, dịch phát sinh kỳ này rồi cộng dồn, hay dịch lại số dư cuối kỳ.
- Có yêu cầu phụ thuộc vào movement, subitem, acquisition/disposal, OCI hoặc posting level.
- Được loại trừ khỏi một bước translation do đã ở group currency hoặc do rule đặc thù.

Chỉ sau khi xác định rule mới chọn tỷ giá để tính lại.

### Lớp 3 — Tái tính bằng quy ước báo giá đã kiểm

Nếu hệ thống đang dùng quy ước **1 USD = R VND**, và không có factor đặc biệt, phép tính minh họa là:

\[
\text{USD sau quy đổi}=\frac{\text{VND nguồn}}{R\;(\text{VND/USD})}
\]

Nếu nguồn tỷ giá được lưu theo chiều ngược, tỷ lệ nhân/chia phải đổi theo đúng quotation và factor. Không tự sử dụng công thức trên khi source currency, target currency hoặc rate quotation khác giả định. Tính ở độ chính xác đủ lớn trước rồi làm tròn theo quy tắc báo cáo.

### Lớp 4 — Đối chiếu kết quả và chênh lệch quy đổi

So sánh **group amount thực tế** trên từng FS item/movement với giá trị tính lại. Sau đó xem:

- Dòng translation difference được tính/ghi vào FS item nào; theo company/unit, period, subitem và posting level nào.
- Phần chênh lệch do **closing so với historical/average**, phần do **carryforward**, phần do **làm tròn**.
- Chênh lệch đã được ghi theo **task và document** nào, có bị đảo hay ghi lại ở lần chạy sau không.
- Report có bị trộn **translated reported data** với **group adjustments**, **elimination postings**, **manual group journals** hoặc ngoại lệ do khác thời điểm extraction không.

Không khẳng định một khoản là CTA hợp lệ chỉ vì **bảng cân đối sau khi bổ sung khoản dư đã cân**. Sai tỷ giá vẫn có thể tạo ra một khoản chênh lệch cân đối có số học đúng nhưng bản chất nghiệp vụ sai.

### Lớp 5 — Truy vết và xác nhận đóng ngoại lệ

Lưu rate source, translation method, log run, local amount, expected group amount, actual group amount, translation difference, document/posting reference và người duyệt. Nếu sửa dữ liệu/tỷ giá, so sánh trước/sau bằng cùng bộ khóa đã chốt; phân biệt chênh lệch do sửa rate với chênh lệch do thêm chứng từ.

## 6. Ví dụ xuyên suốt: VND sang USD cho một consolidation unit

### 6.1. Dữ kiện và giả định

Tập đoàn **GROUP-A** lập báo cáo kỳ 11/2026 bằng **USD**; đơn vị thành viên **UNIT-VN01** báo cáo local currency **VND**. Để minh họa, giả sử phương pháp dịch quy định:

- Tài sản và nợ phải trả cuối kỳ dùng **closing rate: 1 USD = 25.000 VND**.
- Doanh thu, chi phí **phát sinh trong kỳ** dùng **average rate: 1 USD = 24.000 VND**.
- Vốn góp đã hình thành từ trước dùng **historical rate: 1 USD = 20.000 VND**.
- Lợi nhuận giữ lại **đầu kỳ** có số dư đã xác nhận tại group currency là **4.000 USD**, được carry forward; không tự quy đổi lại theo closing rate kỳ hiện tại.
- Lãi trong kỳ tính từ **doanh thu trừ chi phí đã dịch**. Không có cổ tức, thay đổi vốn hoặc OCI khác trong kỳ.
- Bỏ qua các khoản điều chỉnh hợp nhất, thuế, lợi thế thương mại, lợi ích cổ đông không kiểm soát và thay đổi sở hữu. Tất cả khoản được nhận diện đủ, không có chứng từ thiếu và dữ liệu local đã cân.
- Tất cả rate dùng quotation thống nhất VND cho **1 USD**, factor 1:1; làm tròn khi trình bày tới **0,01 USD**.

**Số liệu tại UNIT-VN01 (VND):**

| FS item minh họa | Loại chỉ tiêu | Giá trị local |
|---|---|---:|
| FS-CASH — Tiền và tương đương | Tài sản cuối kỳ | 300.000.000 |
| FS-INV — Hàng tồn kho | Tài sản cuối kỳ | 700.000.000 |
| **Tổng tài sản** | | **1.000.000.000** |
| FS-LIAB — Nợ phải trả | Nợ cuối kỳ | 400.000.000 |
| FS-CAP — Vốn góp | Vốn có tính lịch sử | 300.000.000 |
| FS-RE-OPEN — Lợi nhuận giữ lại đầu kỳ | Carryforward | 100.000.000 |
| FS-REV — Doanh thu kỳ | Kết quả kinh doanh | 600.000.000 |
| FS-EXP — Chi phí kỳ | Kết quả kinh doanh | 400.000.000 |
| **Lợi nhuận kỳ = doanh thu − chi phí** | | **200.000.000** |

Kiểm tra nguồn ở VND:

~~~text
Tổng tài sản = 300.000.000 + 700.000.000 = 1.000.000.000
Nợ + vốn + LN giữ lại đầu kỳ + LN kỳ
              = 400.000.000 + 300.000.000
                + 100.000.000 + 200.000.000
              = 1.000.000.000 VND
~~~

### 6.2. Tính từng nhóm FS item

| FS item / nhóm | Cơ sở | Phép tính | Giá trị USD |
|---|---|---|---:|
| FS-CASH | Closing 25.000 | 300.000.000 / 25.000 | **12.000,00** |
| FS-INV | Closing 25.000 | 700.000.000 / 25.000 | **28.000,00** |
| **Tổng tài sản** | Closing | 12.000 + 28.000 | **40.000,00** |
| FS-LIAB | Closing 25.000 | 400.000.000 / 25.000 | **16.000,00** |
| FS-CAP | Historical 20.000 | 300.000.000 / 20.000 | **15.000,00** |
| FS-RE-OPEN | Carryforward | Lấy số dư group currency đã chốt từ kỳ/năm trước | **4.000,00** |
| FS-REV | Average 24.000 | 600.000.000 / 24.000 | **25.000,00** |
| FS-EXP | Average 24.000 | 400.000.000 / 24.000 | **16.666,67** |
| **Lãi kỳ** | Từ P&L đã dịch | 25.000 − 16.666,67 | **8.333,33** |

Tại nguồn VND, lãi kỳ là **200.000.000 VND**. Không lấy khoản này chia closing rate 25.000 ra 8.000 USD rồi đưa vào cân đối, bởi điều đó sẽ **khác lãi 8.333,33 USD đã xác định từ doanh thu/chi phí** theo average rate của ví dụ.

### 6.3. Tìm translation difference trong mô hình minh họa

Trước khi ghi chênh lệch chuyển đổi, phần **nợ phải trả và vốn chủ sở hữu quy đổi** (bao gồm lãi kỳ đã dịch) là:

~~~text
Nợ phải trả                       16.000,00 USD
Vốn góp                           15.000,00 USD
LN giữ lại đầu kỳ                  4.000,00 USD
Lợi nhuận kỳ đã dịch               8.333,33 USD
Tổng nợ và vốn trước CTA          43.333,33 USD
Tài sản cuối kỳ                   40.000,00 USD

CTA cân đối theo dấu trình bày ví dụ:
  40.000,00 - 43.333,33 = -3.333,33 USD

Kiểm:
  40.000,00
  = 16.000,00 + 15.000,00 + 4.000,00
    + 8.333,33 - 3.333,33
~~~

Trong ví dụ, **CTA = −3.333,33 USD** là khoản điều chỉnh quy đổi trình bày ở phía vốn chủ sở hữu để cân bằng báo cáo theo **quy ước dấu và mô hình minh họa**. Trong tenant SAP thực tế, phải xem **currency translation method, difference FS item, posting rules, sign và journal**; không mặc định mọi khoản −3.333,33 USD đều được ghi vào đúng một tài khoản OCI hay có cùng dấu hiển thị.

**Điều có thể kết luận:** số dư local vẫn cân, các nhóm chỉ tiêu được áp dụng **cơ sở tỷ giá khác nhau**, nên xuất hiện currency translation difference theo quy tắc báo cáo. Điều **chưa được phép kết luận** là CTA tính bằng cách lấy chênh lệch tùy ý rồi ghi sổ tay, hoặc mọi sai lệch cân đối đều là CTA đúng. Cần chứng minh quy tắc, nguồn tỷ giá và posted result trước.

### 6.4. Nếu dùng nhầm tỷ giá: hai lỗi dễ phát hiện

**Lỗi 1 — Tiền mặt bị dịch theo bình quân:**

~~~text
Kết quả đúng:     300.000.000 / 25.000 = 12.000 USD
Kết quả sai:      300.000.000 / 24.000 = 12.500 USD
Chênh lệch sai:   12.500 - 12.000      = +500 USD
~~~

Tài sản group currency bị **phóng đại 500 USD** so với rule của ví dụ. Nếu để hệ thống tạo CTA khác để cân bảng, bảng có thể hết lệch số học nhưng **FS-CASH vẫn sai**. Cần sửa method/mapping/rate của FS-CASH, xác minh kết quả sau rerun và kiểm chứng bút toán khác biệt.

**Lỗi 2 — Doanh thu dịch theo closing rate:**

~~~text
Kết quả đúng:     600.000.000 / 24.000 = 25.000 USD
Kết quả sai:      600.000.000 / 25.000 = 24.000 USD
Chênh lệch sai:   24.000 - 25.000       = -1.000 USD
~~~

Doanh thu và lãi kỳ bị **thấp hơn 1.000 USD**, nếu các khoản khác không đổi. Không giải quyết lỗi bằng cách tăng doanh thu trực tiếp trên báo cáo Group Reporting: hãy truy đúng FS item **FS-REV**, translation key, rate source, kỳ và nhiệm vụ đã chạy.

### 6.5. Không được lấy tỷ giá của cuối tháng thay cho quy tắc lũy kế

Giả sử có một báo cáo đơn giản gồm **hai kỳ độc lập**, mỗi kỳ phát sinh doanh thu **120.000.000 VND**:

| Kỳ | Doanh thu VND | Average rate (VND/USD) | USD khi dịch từng kỳ |
|---|---:|---:|---:|
| Kỳ 1 | 120.000.000 | 24.000 | 5.000,00 |
| Kỳ 2 | 120.000.000 | 26.000 | 4.615,38 |
| **Tổng theo mô hình dịch từng kỳ** | **240.000.000** | Không áp một rate riêng cho toàn bộ | **9.615,38** |

Nếu ai đó lấy toàn bộ **240.000.000 / 26.000 = 9.230,77 USD**, kết quả thấp hơn **384,61 USD** so với **mô hình dịch từng kỳ vừa giả định**. Tuy nhiên, một hệ thống có thể được cấu hình **dịch YTD cumulative theo bình quân lũy kế hoặc quy tắc khác**, rồi xác định số kỳ bằng chênh lũy kế. Vì thế, kết luận cuối cùng phải dựa trên **method đang áp dụng**, không coi việc cộng kỳ là chuẩn mặc định cho mọi triển khai.

## 7. Truy nguyên chênh lệch theo đường dữ liệu SAP

### 7.1. Xác định chênh lệch bắt đầu ở bước nào

Sử dụng chuỗi đối chiếu có dấu vết:

~~~mermaid
flowchart TD
    A[Số nguồn tại FI CO hoặc upload] --> B{Mapping đúng FS item và unit?}
    B -- Không --> C[Sửa nguyên nhân source/mapping có kiểm soát]
    B -- Có --> D{Đúng version period method?}
    D -- Không --> E[Kiểm cấu hình phạm vi và phương pháp]
    D -- Có --> F{Đúng rate type date factor quotation?}
    F -- Không --> G[Kiểm nguồn tỷ giá và điều kiện hiệu lực]
    F -- Có --> H[Tính lại amount theo rule]
    H --> I{Khớp group currency trước adjustments?}
    I -- Không --> J[Kiểm YTD movement carryforward rounding và run log]
    I -- Có --> K[Kiểm translation difference và group journals]
    K --> L{Chênh lệch được giải thích đủ?}
    L -- Không --> J
    L -- Có --> M[Lưu bằng chứng và đóng ngoại lệ]
~~~

### 7.2. Trên Group Reporting cần xem gì?

Tùy ứng dụng và quyền, xem tại **Data Monitor/Consolidation Monitor**, chi tiết task currency translation, dữ liệu của consolidation unit, báo cáo FS item và **group journal entries** hoặc công cụ kiểm tra kết quả quy đổi tương ứng. Các bước thông thường:

1. **Chốt task run:** xác định năm, kỳ, version, unit, thời điểm và trạng thái bước currency translation; kiểm log warning/error và lịch sử chạy lại.
2. **Xem reported data:** đối chiếu FS item/subitem, local amount, posting level, nguồn release/upload/adjustment. Kiểm liệu dữ liệu vừa thêm sau task có được đưa vào lần dịch đang xem không.
3. **Xem method:** ghi từng quy tắc xác định rate/type và difference; kiểm rule cho số dư, movement, P&L, equity và opening balances.
4. **Xem rate:** kiểm currency pair, direction, rate type, ngày/kỳ, quotation, exchange factor và giá trị mà task đã sử dụng thực tế.
5. **Xem translated amounts:** tách local currency, group currency, amount trước/sau các group adjustments, dấu debit/credit và kết quả làm tròn.
6. **Xem translation differences:** FS item đích, period, posting level, subitem, journal reference, thời điểm ghi và trạng thái reversal/re-run.
7. **Đối chiếu bản báo cáo:** chạy cùng drill-down trên một version và cut-off; tách chênh lệch do currency translation khỏi chênh lệch do consolidation eliminations hoặc manual journals.

Trên SAP, có thể có **báo cáo chi tiết theo consolidation unit và FS item** thay vì một màn hình duy nhất tổng hợp toàn bộ thông tin. Khi hệ thống không cho phép drill-down trực tiếp từ tỷ giá về chứng từ nguồn, lưu khóa tài liệu ở các lớp để liên kết bằng báo cáo chuyên dụng.

## 8. Bảng chẩn đoán các nguyên nhân chênh lệch

| Dấu hiệu | Nguyên nhân cần kiểm tra | Phép đối chiếu và cách xử lý |
|---|---|---|
| Tài sản và nợ đều lệch theo một tỷ lệ gần nhau | **Closing rate** sai ngày, sai rate type hoặc chiều báo giá | Kiểm cùng currency pair, ngày, factor; tính lại trên hai FS item độc lập |
| Doanh thu đúng local nhưng sai group | Dùng closing thay average, nhầm kỳ hoặc YTD basis | Đọc P&L translation rule, periodic/cumulative data, rate period |
| Vốn góp thay đổi giá trị group khi không có giao dịch vốn | Re-translation vốn lịch sử theo closing | Truy historical rate, movement và group opening balance |
| Lợi nhuận giữ lại đầu kỳ biến động bất thường | Carryforward sai, điều chỉnh kỳ trước hoặc lấy current rate | Đối chiếu prior-year validated closing group amount và opening movement |
| Không có tỷ giá cho kỳ | Rate source thiếu hoặc valid-from không phù hợp | Kiểm log task, dữ liệu rate có hiệu lực và quyền sửa master; chạy lại sau sửa |
| Kết quả lớn/nhỏ hơn 100 hoặc 1.000 lần | Sai **rate factor**, tỷ lệ exchange ratio hoặc quotation unit | Kiểm niêm yết theo 1/100/1.000 đơn vị và chiều tỷ giá |
| Chỉ một FS item có tỷ giá khác | FS mapping, translation key hoặc special rule riêng | Đọc thuộc tính FS item/subitem và rule matching |
| Báo cáo cân nhưng P&L sai, CTA thay đổi bù | Sai method/rate khiến difference bị dồn sang CTA | Kiểm số từng FS item trước; không đánh dấu PASS chỉ vì bảng cân |
| Chỉ lệch vài xu | Quy tắc làm tròn và currency decimal hoặc tổng sau khi làm tròn | So raw values, rounding stage, sign và journal-level totals |
| Chỉ lệch sau khi chạy consolidation | Reclassification/elimination, group journal, posting level hoặc manual adjustment | So số trước và sau consolidation theo source/posting level |
| Khác số ở hai lần chạy cùng kỳ | Đã sửa rate, nguồn data, FS mapping hoặc method mà chưa lưu version/run snapshot | So audit trail, tỷ giá từng lần, input và log |
| Một số unit khớp, unit khác lệch | Unit currency khác, method assignment riêng, rate source thiếu hoặc dữ liệu unit chưa release | So unit/version/period/method/rate và khối lượng dữ liệu |
| Group P&L sai nhưng local P&L đúng | Quy đổi theo movement khác hoặc bỏ sót một FS item | So FS item detail, nguồn CO/FI, rule translation, sign |
| Lãi/lỗ tỷ giá trong FI bị cộng trùng với CTA | Nhầm **transaction FX gain/loss** và **consolidation translation reserve** | Truy tài khoản FI gốc và rule CTA; giữ hai đối tượng tách biệt |

**Chốt nguyên nhân theo bằng chứng:** một chênh lệch 500 USD có thể xuất hiện do dùng nhầm tỷ giá, thiếu dữ liệu local, hạch toán điều chỉnh ở group currency hoặc cộng trùng journal. Chỉ khi truy được cặp **input → rule/rate → translated amount → journal/output** mới có thể khẳng định nguyên nhân cụ thể.

## 9. Phân biệt CTA với lãi lỗ tỷ giá tại đơn vị

Hai đối tượng dễ bị nhập làm một:

**Lãi/lỗ tỷ giá giao dịch tại công ty thành viên** phát sinh khi doanh nghiệp thanh toán công nợ ngoại tệ, đánh giá lại tiền tệ hoặc xử lý chênh lệch giá theo chính sách. Ví dụ doanh nghiệp có công nợ USD nhưng sổ local dùng VND; khi thanh toán, có thể phát sinh lãi/lỗ tỷ giá **đã ghi ở FI**. Giá trị này là một phần dữ liệu local đưa vào báo cáo nếu FS mapping phù hợp.

**Currency translation difference (CTA)** phát sinh từ quá trình chuyển **báo cáo của consolidation unit sang group currency** với nhiều cơ sở tỷ giá, số dư lịch sử và biến động. Đây là đối tượng của phương pháp Group Reporting và cách trình bày hợp nhất. Không dùng bút toán revaluation tại công ty thành viên để thay thế việc kiểm chênh lệch quy đổi ở tập đoàn.

Ví dụ: một khoản phải thu đã được local FI đánh giá lại từ 240 triệu lên 250 triệu VND, và kết quả 250 triệu VND là số local cuối kỳ đúng. Group Reporting có thể quy đổi **250 triệu VND** theo closing rate thích hợp. Không quy đổi lại **240 triệu** rồi cộng riêng 10 triệu như thể điều chỉnh nguồn chưa có; như vậy có nguy cơ xử lý lặp chênh lệch. Ngược lại, nếu đơn vị gửi báo cáo trước khi hạch toán revaluation bắt buộc, cần xử lý dữ liệu nguồn trước khi kết luận currency translation đúng.

## 10. Tương tác với FI/CO, mua hàng, bán hàng và logistics

Đối với SAP_FUNCTIONAL, công việc không dừng ở Group Reporting:

| Nguồn | Sai lệch có thể lan sang báo cáo tập đoàn | Bằng chứng cần đối chiếu |
|---|---|---|
| **FI G/L** | Journal post sai company code, account, period; revaluation hoặc reversal chưa cập nhật nguồn hợp nhất | Accounting document, posting date, currency, ledger, account mapping, status |
| **CO / quản trị** | Chi phí phân bổ, settlement, WIP hoặc variance chưa hoàn tất khiến P&L khác dữ liệu dự kiến | Cost object, settlement, CO line item, kỳ và dữ liệu báo cáo đã release |
| **MM / mua hàng** | GR/IR, hàng tồn, hóa đơn nhà cung cấp và chênh lệch giá chưa post đúng cut-off | PO, GR, invoice, FI document, stock/valuation, FS mapping |
| **SD / bán hàng** | Billing chưa chuyển accounting, doanh thu kỳ chưa khớp; hàng đã PGI nhưng billing kỳ khác | Sales order, delivery, billing status, FI document, AR/revenue |
| **PP / sản xuất** | Settlement/WIP/variance thay đổi tài sản và chi phí trước khi release data | Production order, costing, settlement, inventory posting |
| **Logistics / kho** | Stock in transit, nhập xuất chậm hoặc sai stock type dẫn đến sai tài sản tại cut-off | Movement, stock overview, chứng từ kho, đối chiếu plant/company |
| **Intercompany** | Hai công ty báo cáo khác kỳ hoặc khác đối tác/tỷ giá; loại trừ nội bộ không khớp | Partner unit, document reference, group currency before/after translation, elimination journal |

Nếu công ty A và B có cùng một giao dịch liên công ty, **hai bên có thể báo cáo theo local currency khác nhau**. Chênh lệch sau quy đổi có thể gồm thời điểm, tỷ giá, thuế, số lượng, pricing và mapping, không chỉ do sai tỷ giá. Cần đối chiếu **giao dịch nguồn và intercompany matching** trước khi đưa phần dư vào khoản xử lý hợp nhất.

## 11. Bộ kiểm thử tối thiểu cho currency translation

| Mã | Điều kiện kiểm thử | Kết quả mong đợi |
|---|---|---|
| **T01 — Tài sản closing** | FS-CASH 300 triệu VND, closing 25.000 | **12.000 USD**; đúng FS item, rate, ngày, amount |
| **T02 — Nợ closing** | FS-LIAB 400 triệu VND | **16.000 USD** và đối chiếu đúng ngày |
| **T03 — P&L average** | FS-REV 600 triệu VND, average 24.000 | **25.000 USD**; không dùng closing 25.000 |
| **T04 — Vốn lịch sử** | FS-CAP 300 triệu VND, historical 20.000 | **15.000 USD**; không tự dịch lại theo closing |
| **T05 — Opening carryforward** | RE opening 100 triệu VND, số validated group prior = 4.000 USD | Dùng **4.000 USD** theo rule; có reference đến số dư đã chốt |
| **T06 — Net income** | Revenue 600 triệu, expenses 400 triệu; average 24.000 | Lãi group **8.333,33 USD**, khớp P&L sau dịch |
| **T07 — CTA** | Bộ số liệu mục 6 | Khoản điều chỉnh minh họa **−3.333,33 USD** theo sign của bài, bảng cân |
| **T08 — Sai rate cho cash** | Dùng 24.000 thay 25.000 | Phát hiện tài sản lệch **+500 USD**, truy rule/rate |
| **T09 — Sai rate cho revenue** | Dùng 25.000 thay 24.000 | Phát hiện doanh thu lệch **−1.000 USD** |
| **T10 — Rate factor** | Tỷ giá nguồn được niêm yết cho 100 đơn vị | Hệ thống áp tỷ lệ chuyển đổi đúng; không lệch 100 lần |
| **T11 — YTD/period** | Hai kỳ doanh thu 120 triệu VND, rates 24.000/26.000 | Kết quả nhất quán với rule periodic hoặc cumulative đã cấu hình; giải thích chênh lệch giữa các cách |
| **T12 — Missing rate** | Thiếu rate bắt buộc tại ngày/kỳ | Task nêu lỗi/ngoại lệ phù hợp, không âm thầm dùng tỷ giá tự suy đoán |
| **T13 — Rerun** | Rate được sửa sau lần dịch đầu | Có run/audit trail, không trùng journal và số mới đúng rule |
| **T14 — Mapping error** | Một G/L account bị map sai FS item | Nhận diện đúng sai lệch nguồn/rule, không điều chỉnh CTA để che lỗi |
| **T15 — Intercompany** | Hai consolidation unit dùng LC khác nhau | Truy đối tác và translation trước/sau loại trừ; giải thích phần dư đúng bản chất |

Trong test lỗi, “PASS” nghĩa là **phát hiện được ngoại lệ và hành vi kiểm soát đúng**, không phải cố gắng làm cho tổng số luôn cân bằng bằng mọi giá. Mỗi test cần lưu input, expected, actual, document/run reference, người kiểm và kết quả.

## 12. Mẫu biên bản truy nguyên chênh lệch quy đổi

~~~text
Đối tượng:       GROUP-A / UNIT-VN01
Version:         ACTUAL-2026 (mã học tập)
Fiscal period:   2026/11
Currency pair:   VND -> USD
Run/cut-off:     <task, run ID, thời điểm và trạng thái>

FS item:         <mã và tên>
Subitem/movement:<mã>
Source amount:   <... VND; debit/credit sign>
Translation rule:<method / key / rate type>
Rate:            <R VND/USD; key date/period; source/factor>
Expected group:  <... USD, chưa làm tròn + số sau làm tròn>
Actual group:    <... USD trên kết quả task>
Difference:      <actual - expected; sign>

Kết quả rà soát:
  Source mapping:      PASS / EXCEPTION
  Rate/type/date:      PASS / EXCEPTION
  Quote/factor:        PASS / EXCEPTION
  Carryforward/YTD:   PASS / EXCEPTION
  Group adjustments:  PASS / EXCEPTION
  CTA/rounding:        PASS / EXCEPTION
  Journal/reference:  <số tài liệu và posting level>

Nguyên nhân:    <bằng chứng nguồn hoặc log xác nhận>
Hành động:      <sửa mapping/rate/method/source nếu có quyền>
Approval:      <người phê duyệt và thời điểm>
Readback:      <run mới, group amount mới, journal và báo cáo>
Trạng thái:    OPEN / RESOLVED / ACCEPTED WITH EXPLANATION
~~~

**Tiêu chí đóng ngoại lệ:** bộ khóa phạm vi đã xác nhận; local amount trùng nguồn; FS item/movement được xác định đúng; tỷ giá phù hợp method; phép tính số học kiểm lại được; tài liệu/group postings khớp kết quả sau chạy; khoản CTA hoặc chênh lệch khác có phân loại, sign, reference và phê duyệt thích hợp. Nếu có khoản sai lệch chưa giải thích, giữ OPEN và không kết luận báo cáo đã QA.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Doanh thu 600.000.000 VND có average rate 24.000 VND/USD, closing rate 25.000 VND/USD. Theo rule của ví dụ, doanh thu bằng bao nhiêu USD?

**Câu 2.** Tiền mặt 300.000.000 VND được dịch theo average rate thành 12.500 USD trong khi method quy định closing rate. Chênh lệch là bao nhiêu và có thể sửa bằng bút toán CTA để coi như đã đúng không?

**Câu 3.** Vì sao lợi nhuận 200.000.000 VND không được tự lấy chia closing 25.000 để tạo net income group currency trong bảng mục 6?

**Câu 4.** Với dữ kiện mục 6, CTA theo quy ước dấu của bài là bao nhiêu? Có thể khẳng định tất cả hệ thống SAP đều ghi cùng dấu và cùng một FS item không?

**Câu 5.** Số dư retained earnings đầu kỳ có giá trị group currency đã được carry forward từ năm trước. Có nên dịch lại toàn bộ local amount theo closing rate tháng hiện tại để “cập nhật” không?

**Câu 6.** Báo cáo vừa chạy lại cho kết quả khác lần trước, dù cùng đơn vị và kỳ. Những bằng chứng nào giúp phân biệt chênh lệch do sửa rate với chênh lệch do source mới?

**Tự đối chiếu:**

1. **25.000 USD** = 600.000.000 / 24.000. Dùng closing sẽ cho 24.000 USD và sai 1.000 USD theo rule.
2. **+500 USD**; cần sửa tỷ giá/rule áp cho FS-CASH và chạy/đối chiếu lại. CTA cân bảng không biến số cash sai thành đúng.
3. Lãi group được suy từ **doanh thu 25.000 trừ chi phí 16.666,67 = 8.333,33 USD**, theo average rate. Chia 200 triệu cho closing cho 8.000 USD, không khớp P&L.
4. Theo mô hình minh họa, **−3.333,33 USD**. Phương pháp, posting, dấu và FS item CTA thực tế phải đối chiếu cấu hình, không mặc định.
5. **Không**, khi rule yêu cầu carryforward số group currency đã kiểm chứng. Cần xem opening balances, prior-year closing và movement.
6. So sánh **input snapshot, reported-data release, mapping, method assignment, rate type/date/value/factor, run ID, journal và reconciliation report** giữa hai lần chạy.

**Ghi nhớ khi làm SAP Functional:** kiểm chứng quy đổi phải đi từ **dữ liệu local và FS item đúng → loại chỉ tiêu/movement → method/rate type/key date → quotation/factor → group amount → translation difference → group journal và báo cáo**. Nếu chỉ kiểm thấy bảng cân mà không giải thích tỷ giá của từng nhóm chỉ tiêu, chưa thể kết luận kết quả quy đổi đáng tin cậy.
