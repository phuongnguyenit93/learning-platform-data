# Lập sơ đồ mô hình và danh sách đầu ra của space

> **Trọng tâm bài học:** Lập bản đồ mô hình và sổ đầu ra để người nhận chọn đúng đối tượng, đúng ngữ nghĩa và đúng phạm vi chứng từ. **Nguyên tắc cốt lõi:** Mỗi đầu ra phải nối được định danh, grain, công thức, danh tính và mốc nguồn với bằng chứng kiểm chứng; một hình đẹp hoặc tổng tiền khớp không thay thế các cửa đó.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt sơ đồ logic, E/R model, lineage và bản đồ vận hành; ghi đúng giới hạn của từng hiện vật.
2. Lập danh mục object theo môi trường, space, technical name và type, rồi tách các điểm tiêu thụ được phép khỏi thành phần nội bộ.
3. Đặc tả O1/O2/O3 bằng grain, khóa, measure, currency, audience, owner, version và freshness có thể đối chiếu.
4. Theo dấu một cột, một dòng và một tổng từ fixture đến output; tính lại tỷ lệ theo ngữ cảnh thay vì cộng phần trăm.
5. Phát hiện mất dòng 0, thiếu P99, fan-out text, sai lệch bù trừ và liên kết inventory không thống nhất.
6. Lập gói bàn giao có tiêu chí chấp nhận, ngoại lệ và trạng thái bằng chứng riêng, không nhầm thiết kế với triển khai hoặc runtime đã đạt.

Một space có nhiều view, table và analytic model chưa phải một sản phẩm dữ liệu có thể bàn giao. Người nhận cần biết đầu ra nào dùng để phân tích, đầu ra nào dùng để truy chứng từ, phạm vi danh tính nào được phép đọc, số tiền có ý nghĩa gì và sơ đồ đang mô tả thiết kế hay trạng thái đã quan sát. Nếu chỉ gửi ảnh các hộp nối nhau, nhóm tiếp theo vẫn có thể chọn nhầm đối tượng, cộng sai tỷ lệ hoặc dùng một tổng đúng làm bằng chứng cho một đường đọc chưa kiểm.

Bài này thuộc chương **Không gian Datasphere** của **SAP Data Analytics**. Mục tiêu là lập một gói mô tả mô hình và đầu ra gắn với chứng từ, đủ để người khác chọn đúng điểm tiêu thụ và đối chiếu số liệu. Các hệ đích như SAP Analytics Cloud, Excel hoặc công cụ BI chỉ xuất hiện ở ranh giới tiêu thụ; bài không xây báo cáo SAC, không mô hình lại BW/4HANA và không biến việc liệt kê object thành một quy trình triển khai.

> **Phạm vi an toàn:** Toàn bộ tên space, đối tượng, người dùng, số chứng từ, thời điểm và số liệu trong bài là giả lập. Mã JavaScript chỉ tính trên hằng số, không gọi mạng, không đăng nhập SAP, không đọc dữ liệu thật và không tạo hoặc triển khai object. Gói thiết kế dưới đây chưa phải bằng chứng rằng một tenant, connection, quyền hoặc báo cáo đã chạy thành công.

Kết quả người học cần tạo ra gồm: danh mục object đủ định danh; sơ đồ luồng và sơ đồ quan hệ có chú giải; sổ đầu ra được phép; hợp đồng chỉ tiêu; bảng đối chiếu từ chứng từ tới đầu ra; danh sách ngoại lệ, trách nhiệm và trạng thái bằng chứng. Một gói tốt trả lời được cả hai câu hỏi: **“Tôi nên dùng đầu ra nào?”** và **“Tôi dựa vào đâu để tin ý nghĩa cùng số liệu của đầu ra đó?”**

## 1. Tách bốn loại sơ đồ trước khi vẽ

### 1.1. Sơ đồ sản phẩm, quan hệ, lineage và vận hành không thay thế nhau

Trong công việc thực tế, cùng chữ “model” có thể chỉ nhiều hiện vật khác nhau. Trước khi chụp màn hình hoặc vẽ Mermaid, ghi rõ loại sơ đồ và câu hỏi nó trả lời.

| Loại hiện vật | Câu hỏi chính | Nội dung nên có | Điều chưa được chứng minh |
|---|---|---|---|
| Bản đồ mô hình logic của sản phẩm | Dữ liệu nào đi tới những đầu ra nào, qua quy tắc nào? | Ranh giới space, định danh object, luồng xử lý, điểm tiêu thụ | Object đã tồn tại, deployed hoặc có dữ liệu đúng |
| Sơ đồ thực thể–quan hệ, E/R | Fact liên hệ dimension, text và hierarchy bằng khóa nào? | Vai trò thực thể, grain, khóa, association và cardinality dự kiến | Số dòng thực tế, dữ liệu chiều duy nhất hoặc đầy đủ |
| Impact and Lineage Analysis | Object/cột bắt nguồn từ đâu và ảnh hưởng gì? | Quan hệ metadata quan sát được, phạm vi và quyền của người xem | Tính đúng số tiền hoặc danh sách consumer ngoài phạm vi metadata |
| Bản đồ vận hành | Dữ liệu được cập nhật khi nào, bởi ai và tới checkpoint nào? | Chủ nhiệm vụ, mốc nguồn, lần nạp chấp nhận, ngoại lệ | Lịch sử dữ liệu chỉ từ thời điểm object deploy |

[SAP Learning — Working with Entity Relationship Models](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-entity-relationship-models_a670c923-7b34-4623-a2e2-215ba513bcbc) mô tả E/R model là cách sắp xếp và quản lý một tập table/view cùng các quan hệ. Công cụ có thể chỉnh sửa nội dung mô hình, không chỉ vẽ ảnh. Trong bài học này, ta **chỉ lập đặc tả và đọc mô hình giả lập**, không thực hiện các thao tác sửa hoặc deploy trong công cụ.

Một E/R model không phải analytic model. Một view được đặt trên hình cũng chưa tự trở thành interface cho SAC. Hai danh từ cùng có “model” nhưng vai trò tiêu thụ khác nhau, nên phải ghi loại object chứ không suy từ tiền tố hoặc màu hộp.

### 1.2. Chốt nghĩa của mũi tên và đường biên

Bộ chú giải của bài dùng các quy ước sau. Đây là quy ước tài liệu của tình huống, không phải tuyên bố mọi biểu tượng trong SAP có cùng cách vẽ.

- **Đường liền A → B:** B dùng dữ liệu từ A trong logic được mô tả. Chú thích cạnh phải nêu lọc, projection, join, aggregation hoặc tiêu thụ.
- **Đường nét đứt:** quan hệ ngữ nghĩa hoặc ngữ cảnh chính sách; không mặc nhiên là một phép join vật lý đang chạy.
- **Khung space:** ranh giới sở hữu và phạm vi quản trị trong thiết kế, không phải máy chủ hoặc cam kết cô lập mọi loại tài nguyên.
- **Object bên ngoài khung:** nguồn hoặc consumer thuộc chủ khác; chỉ đưa vào phần thông tin đã được phép biết.
- **Nhãn `DESIGNED`:** trạng thái trong gói này. Không đổi thành `DEPLOYED`, `OBSERVED` hay `PASS` chỉ vì sơ đồ không có cạnh đứt.

Không trộn association với phép biến đổi dữ liệu. Association mô tả quan hệ ngữ nghĩa có thể được sử dụng khi truy vấn; một join trong view đã định nghĩa cách kết hợp dòng cụ thể. Nếu dùng cùng một kiểu cạnh cho cả hai, người đọc dễ hiểu sai nơi tiền bị nhân hoặc nơi thuộc tính được chọn.

### 1.3. Lineage có hướng và có giới hạn nhìn thấy

[SAP Learning — Outlining Objects in SAP Datasphere](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-objects-in-sap-datasphere_e433cdfd-d2c9-4b74-86ce-526090925d74) phân biệt lineage nhìn ngược về nguồn và impact nhìn về phía các object phụ thuộc. Data Analysis tập trung luồng dữ liệu; Dependency Analysis còn xét association và data access control. Vì vậy, khi ghi một ảnh phân tích, phải lưu chế độ đang xem, object gốc và mức đã mở rộng.

Theo [SAP Help — Impact and Lineage Analysis](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/9da4892cb0e4427ab80ad8d89e6676b8.html), object hoặc space không được phép xem có thể xuất hiện dưới dạng bị khóa/Unauthorized. Phần đó là **khoảng thiếu bằng chứng**, không phải chứng minh rằng phía sau không còn nguồn hoặc consumer. Không tự xin quyền rộng hơn hay thử đường đọc khác để hoàn thiện hình; ghi ranh giới và chuyển đầu mối được giao xác nhận.

Trong gói bàn giao nên có hai cột: “nhìn thấy trong công cụ” và “được chủ hệ thống xác nhận ngoài công cụ”. Một workbook hoặc bản xuất ngoài repository có thể không nằm trong sơ đồ người lập đang có. Chỉ ghi đã bao phủ các consumer trong phạm vi thực sự được kiểm.

## 2. Xác định đơn vị kiểm kê và các loại đầu ra

### 2.1. Định danh object bằng đủ vị trí

Định danh dùng trong bài là bộ `(ENV_REF, SPACE, TECHNICAL_NAME, OBJECT_TYPE)`. Thêm phiên bản thiết kế/triển khai đã quan sát nếu có. Tên nghiệp vụ giúp người đọc hiểu, nhưng không thay định danh kỹ thuật. Hai space có thể dùng cùng technical name; một nhãn “Doanh thu” cũng có thể che hai công thức khác nhau.

Phiếu kiểm kê tối thiểu cần các nhóm dữ kiện sau:

| Nhóm | Trường phải ghi | Ví dụ trong gói giả lập |
|---|---|---|
| Định danh | Môi trường tham chiếu, space, technical name, type, business name | LAB-DESIGN / SP_FIN / V_DOC_FACT / View / Dòng chứng từ phân tích |
| Nội dung | Grain, khóa, bộ lọc cố định, cột tiền và currency | Một dòng chứng từ; nguồn/client/ledger/công ty/năm/chứng từ/item |
| Quan hệ | Nguồn dữ liệu, association, biến đổi chính, chính sách liên quan | V_DOC_INPUT; quan hệ sản phẩm; không đổi dấu amount |
| Trách nhiệm | Business owner, technical owner, người xác nhận ngữ nghĩa | FIN_OWNER / FIN_MODEL / FIN_STEWARD |
| Thời gian | Contract version, snapshot/checkpoint, source-as-of, ngày cập nhật hồ sơ | MAP-10/V1, S1, 09:00+07:00 |
| Tiêu thụ | Nội bộ, nhận share, analytic hoặc relational; consumer và audience | O1 cho nhà phân tích, O2 cho đối soát chi tiết |
| Bằng chứng | Thiết kế, quan sát metadata, số liệu, quyền, phần chưa thử | DESIGNED; fixture checked; runtime chưa chạy |

Không dùng `OWNER = IT` làm câu trả lời đầy đủ. Chủ nghiệp vụ quyết định nghĩa chỉ tiêu; người mô hình hóa chịu logic kỹ thuật; người vận hành chịu checkpoint; quản trị truy cập xác nhận đường danh tính. Một người có thể giữ nhiều vai trò, nhưng trách nhiệm vẫn cần tách để biết chuyển câu hỏi cho ai.

### 2.2. Danh mục object không đồng nghĩa danh sách đầu ra

Danh mục object bao gồm cả thành phần nội bộ. Danh sách đầu ra chỉ gồm những điểm mà một nhóm nhận cụ thể được phép dùng theo hợp đồng. Một table nguồn nằm trên sơ đồ không vì thế trở thành đầu ra có thể cấp cho mọi consumer.

Phân biệt ba nhãn:

1. **Dùng nội bộ trong chuỗi:** hỗ trợ chuẩn hóa, kiểm chất lượng hoặc tạo fact.
2. **Dùng lại giữa space:** tham chiếu chia sẻ được duyệt, có chủ sở hữu hai phía và ranh giới quyền riêng.
3. **Tiêu thụ bên ngoài Datasphere:** đúng loại artifact/giao diện, consumer, danh tính và chính sách của đường đó.

[SAP Help — Modeling Data in the Data Builder](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/5c1e3d4a49554fcd8fcf199d664d1109.html) phân biệt semantic usage của các thực thể với analytic model phục vụ phân tích. [Create a Fact to Contain Measurable Data](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/30089bd2aa754ab996a62cf5842ae60a.html) cũng phân biệt thuộc tính Expose for Consumption của view với việc dùng fact làm nguồn cho analytic model. Vì thế không bật expose cho mọi view trung gian “để chắc chắn consumer thấy được”.

### 2.3. Chọn đầu ra analytic hay relational theo câu hỏi

[SAP Learning — Working with Analytic Models](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-analytic-models_c7cf24f2-5b59-4fe4-b992-08dc0376f294) mô tả analytic model sử dụng fact cùng các dimension, hỗ trợ measure, filter, biến và các khả năng ngữ nghĩa. Calculated measure được tính sau aggregation trong ngữ cảnh mô hình đó. Điều này phù hợp với tỷ lệ cần tính lại khi đổi chiều, nhưng không cho phép suy mọi client đọc bằng SQL sẽ nhận cùng hành vi.

[SAP Help — Consuming Data Exposed by SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/d7d56284bb5148c887ac4054689bfbca.html) liệt kê các đường tiêu thụ theo loại object. Bài chọn hai hướng thiết kế: O1 là analytic model cho đường live được hỗ trợ; O2 là view chi tiết quan hệ cho đối soát qua interface tương thích đã được duyệt. Đây là **lựa chọn cần kiểm chứng theo phiên bản**, không phải cấu hình kết nối có thật hoặc cam kết mọi connector giữ trọn hierarchy/measure của O1.

## 3. Hợp đồng tình huống MAP-10

### 3.1. Câu hỏi nghiệp vụ và phạm vi

Nhóm tài chính cần một space báo cáo cho tháng kiểm soát. Họ muốn:

- Xem NET, COST và MARGIN theo công ty, sản phẩm và currency.
- Drill từ tổng về các dòng chứng từ được phép để giải thích chênh lệch.
- Giữ một dòng sản phẩm chưa có mô tả, thay vì xóa nó khỏi tổng.
- Biết mốc nguồn của số đang xem và ai chịu trách nhiệm nếu mô tả hoặc số liệu thiếu.

Bài **không** nhận yêu cầu cộng USD với EUR, quy đổi tiền, xác nhận doanh thu pháp định, ghi sổ, sửa chứng từ, tạo role hay triển khai space. Mã nghiệp vụ không khẳng định tương ứng với một CDS view hoặc bảng SAP chuẩn.

Các giả định được chốt cho mọi bảng số trừ khi một ca nói khác:

| Thành phần | Hợp đồng MAP-10/V1 |
|---|---|
| Loại space trong thiết kế | HANA database space; không áp nguyên E/R/view/analytic model này cho file space |
| Môi trường | LAB-DESIGN, chỉ tài liệu và dữ liệu tổng hợp |
| Nguồn/client/ledger | SYN / 100 / 0L |
| Năm và kỳ | FISCAL_YEAR = 2026; PERIOD = 011, không suy từ tháng dương lịch |
| Trạng thái | POSTED |
| Checkpoint | SNAPSHOT = S1, một ảnh chụp thay thế, không append với S0 |
| SOURCE_AS_OF | 2026-12-01T09:00:00+07:00 |
| Thời điểm kiểm fixture | 2026-12-01T09:25:00+07:00 |
| Chính sách độ mới | Tối đa 30 phút trong tình huống, không phải mặc định SAP |
| Tiền | NET và COST có dấu; currency của từng dòng, không chuyển đổi |
| Precision học tập | Amount hai số lẻ; đối chiếu tiền theo cent, dung sai 0 cent |
| Tỷ lệ | MARGIN = NET − COST; MARGIN_RATE = SUM(MARGIN) / SUM(NET), nếu mẫu 0 thì chưa xác định |
| Text | Ngữ cảnh tiếng Việt; thiếu text giữ khóa sản phẩm và cờ MISSING_TEXT |
| Bằng chứng | Kết quả số là kỳ vọng từ fixture, không phải nhật ký SAP |

Thông tin về database/file space được đối chiếu với [SAP Help — Acquiring and Preparing Data in the Object Store](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/2a6bc3f6d79b4c39a01b6d58d043fbaf.html). Loại space là một phần của hồ sơ; không áp một công cụ hoặc cấu trúc được mô tả cho HANA database space sang mọi loại storage.

### 3.2. Hai persona và hai cửa quyền

Hợp đồng giả lập có U_A được phép A100; U_AB được phép A100 và B200; U_NONE được phép truy cập điểm kiểm giả lập nhưng không có công ty được phép trong tập này. C300 không thuộc hai persona chính. Tài khoản không có quyền object là một trạng thái **từ chối**, khác U_NONE nhận tập rỗng hợp lệ.

Có hai cửa độc lập:

- **Cửa thao tác và object:** danh tính có quyền dùng đúng đầu ra qua đường đã được duyệt hay không.
- **Cửa dòng:** trong đầu ra đó, tập chứng từ có đúng phạm vi công ty đã chốt hay không.

Gói thiết kế giả định nguồn được bảo vệ trong vùng tin cậy SP_CORE và đưa sang SP_FIN qua hợp đồng C_DOC1. Người nhận không được đưa vào vùng nguồn chỉ để “thấy đủ dữ liệu”. [SAP Learning — Working with Data Access Controls](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-data-access-controls_d25acd35-1aa9-483d-b287-6b8918cbe9d3) nhấn mạnh ngữ cảnh thực thi khi share/consume. Trong tài liệu này, ma trận persona là kỳ vọng độc lập; một `filter` trong JavaScript chỉ mô phỏng kỳ vọng, **không phải triển khai hoặc kiểm chứng DAC**.

Nếu không có bằng chứng về danh tính hiệu lực hay đường bảo vệ, ghi UNKNOWN. Không dùng preview người mô hình hóa thay người tiêu thụ, không thử đối tượng ngoài kế hoạch và không mở quyền để làm số khớp.

## 4. Fixture chứng từ, dimension và số tham chiếu

### 4.1. Mười bốn dòng đầu vào

Mọi dòng có SOURCE = SYN, CLIENT = 100 và LEDGER = 0L. Bảng viết số nguyên để dễ tự tính; hợp đồng kỹ thuật vẫn là tiền hai số lẻ. LINE_ID là nhãn tiện đối chiếu trong bài; khóa dòng đầy đủ là `(SOURCE, CLIENT, LEDGER, COMPANY, FISCAL_YEAR, DOCUMENT, ITEM)` trong **một** snapshot. Nếu giữ nhiều snapshot chung kho, định danh phiên bản phải có SNAPSHOT riêng.

| LINE_ID | COMPANY | YEAR | PERIOD | DOCUMENT | ITEM | PRODUCT | STATE | SNAPSHOT | CURR | NET | COST |
|---|---|---:|---|---|---|---|---|---|---|---:|---:|
| L01 | A100 | 2026 | 011 | D001 | 10 | P01 | POSTED | S1 | USD | 1000 | 600 |
| L02 | A100 | 2026 | 011 | D001 | 20 | P02 | POSTED | S1 | USD | 300 | 180 |
| L03 | A100 | 2026 | 011 | D002 | 10 | P01 | POSTED | S1 | USD | -100 | -60 |
| L04 | A100 | 2026 | 011 | D003 | 10 | P03 | POSTED | S1 | USD | 0 | 0 |
| L05 | A100 | 2026 | 011 | D004 | 10 | P99 | POSTED | S1 | USD | 200 | 130 |
| L06 | A100 | 2026 | 011 | D005 | 10 | P02 | POSTED | S1 | EUR | 500 | 350 |
| L07 | B200 | 2026 | 011 | D001 | 10 | P01 | POSTED | S1 | USD | 600 | 360 |
| L08 | B200 | 2026 | 011 | D006 | 10 | P03 | POSTED | S1 | USD | -50 | -30 |
| L09 | B200 | 2026 | 011 | D007 | 10 | P02 | POSTED | S1 | EUR | 100 | 70 |
| L10 | C300 | 2026 | 011 | D008 | 10 | P01 | POSTED | S1 | USD | 900 | 540 |
| L11 | A100 | 2026 | 010 | D009 | 10 | P01 | POSTED | S1 | USD | 70 | 42 |
| L12 | A100 | 2026 | 011 | D010 | 10 | P01 | DRAFT | S1 | USD | 80 | 48 |
| L13 | A100 | 2025 | 011 | D011 | 10 | P02 | POSTED | S1 | USD | 90 | 54 |
| L14 | A100 | 2026 | 011 | D012 | 10 | P02 | POSTED | S0 | USD | 40 | 24 |

D001 của A100 có hai item. D001 của B200 là chứng từ khác vì COMPANY khác. Không đếm ba dòng đó thành một chứng từ duy nhất bằng `COUNT(DISTINCT DOCUMENT)`. Cũng không coi dòng L04 bằng 0 là “không có giao dịch”: khóa D003/10 vẫn là một phần bắt buộc của sản phẩm.

### 4.2. Dimension và text của sản phẩm

Dimension sản phẩm trong tình huống có khóa `(SOURCE, CLIENT, PRODUCT)`. Mã sản phẩm được giả định dùng chung giữa các công ty **trong đúng nguồn/client này**; không suy rộng giả định sang nguồn SAP khác. Ba dòng dimension và sáu dòng text được khai đầy đủ:

| PRODUCT | CATEGORY | Tên vi | Tên en |
|---|---|---|---|
| P01 | GOODS | Thiết bị | Equipment |
| P02 | SERVICE | Dịch vụ | Service |
| P03 | ADJUST | Điều chỉnh | Adjustment |

Bảng text logic có hai bản ghi cho mỗi sản phẩm, theo LANG = vi/en. P99 không có dimension và không có text. Khi cần nhìn nhãn trong fixture, chỉ chọn vi và ghép trái theo đủ khóa định danh sản phẩm. Nếu ghép cả hai ngôn ngữ mà không có quy tắc chọn, mỗi dòng P01/P02/P03 khớp hai lần; P99 vẫn giữ một dòng không khớp.

Trong E/R model, cần ghi đúng identifier được map cho association text theo loại thực thể. Việc chọn ngôn ngữ của ngữ cảnh tiêu thụ không được nhầm thành khẳng định cứ ghép đủ toàn bộ khóa vật lý của text là tự có cùng cơ chế ngữ nghĩa. Bảng ghép minh họa ở đây chỉ để tính số kiểm soát cho một phép làm giàu tiếng Việt đã chốt.

[SAP Learning — Working with Entity Relationship Models](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-entity-relationship-models_a670c923-7b34-4623-a2e2-215ba513bcbc) mô tả quy tắc association theo semantic usage và việc map khóa đích. Ký hiệu quan hệ trong hồ sơ phải đi kèm điều kiện khóa, không chỉ nhãn “many-to-one”. Metadata cardinality là phát biểu cần được dữ liệu hỗ trợ, không phải lệnh tự xóa các bản ghi khớp nhiều lần.

### 4.3. Tập kỳ vọng và số nhóm

Sau bộ lọc hợp đồng năm/kỳ/trạng thái/S1, còn L01–L10. Sau phạm vi persona:

- U_A: L01–L06, sáu dòng và năm chứng từ đầy đủ khóa.
- U_AB: L01–L09, chín dòng và tám chứng từ.
- U_NONE: không có dòng; không chuyển trạng thái này thành một chứng từ có amount 0.

| Persona | COMPANY | CURR | Số dòng | Số chứng từ trong nhóm | NET | COST | MARGIN |
|---|---|---|---:|---:|---:|---:|---:|
| U_A | A100 | USD | 5 | 4 | 1400 | 850 | 550 |
| U_A | A100 | EUR | 1 | 1 | 500 | 350 | 150 |
| U_AB | A100 | USD | 5 | 4 | 1400 | 850 | 550 |
| U_AB | A100 | EUR | 1 | 1 | 500 | 350 | 150 |
| U_AB | B200 | USD | 2 | 2 | 550 | 330 | 220 |
| U_AB | B200 | EUR | 1 | 1 | 100 | 70 | 30 |

Số chứng từ là số phân biệt trong từng nhóm. Với nguồn khác, một chứng từ có thể đóng góp nhiều currency hoặc nhóm nên không được cộng các số distinct nhóm để suy distinct toàn phạm vi. Trong fixture này, tổng tám chứng từ của U_AB phải được đếm lại trên bộ khóa chứng từ, không suy một công thức tổng quát từ kết quả tình cờ cộng được.

Khi bỏ COMPANY khỏi phân tích của U_AB nhưng vẫn giữ CURR, USD có NET/COST/MARGIN = **1950/1180/770**; EUR = **600/420/180**. Tỷ lệ USD là `770/1950 ≈ 39.487179%`; EUR là 30%. Không cộng các tỷ lệ A100/B200, không cộng USD và EUR thành một tổng tiền 2550 không đơn vị hợp lệ.

Riêng P03/USD của U_A có NET = COST = MARGIN = 0, nên tỷ lệ chưa xác định theo hợp đồng. P03/USD của U_AB có thêm L08 âm và cho tỷ lệ dương `-20/-50 = 40%`; không diễn đạt số phần trăm dương đó như một dòng doanh thu dương mới.

## 5. Sản phẩm mẫu: gói bản đồ mô hình và đầu ra

### 5.1. Danh mục object trong thiết kế

Tất cả các dòng sau đều có ENV_REF = LAB-DESIGN, CONTRACT = MAP-10/V1 và trạng thái **DESIGNED**. Không có deployment ID, dữ liệu runtime hoặc quyền thực đã được quan sát. Tiền tố dùng để đọc tài liệu, không phải bắt buộc của SAP.

| ID | SPACE / TECHNICAL_NAME | Loại và vai trò dự kiến | Grain/khóa chính trong hợp đồng | Chủ kỹ thuật |
|---|---|---|---|---|
| N01 | SP_CORE / T_DOC_S1 | Local table giả lập giữ checkpoint | Khóa dòng đầy đủ và SNAPSHOT nếu lưu nhiều checkpoint | CORE_OPERATOR |
| N02 | SP_CORE / V_DOC_SCOPE | View phạm vi chứng từ cùng chính sách được quản trị | Dòng chứng từ; giữ amount, currency, năm/kỳ, snapshot | CORE_MODEL |
| N03 | SP_FIN / V_DOC_INPUT | View cục bộ dùng nguồn nhận theo C_DOC1 | Cùng dòng và khóa hợp đồng; không ghi đè nguồn | FIN_MODEL |
| N04 | SP_FIN / V_DOC_FACT | View, semantic usage dự kiến Fact | Dòng chứng từ; NET/COST; quan hệ sản phẩm | FIN_MODEL |
| N05 | SP_REF / D_PRODUCT | Dimension nguồn được duyệt | SYN/100/PRODUCT, ba sản phẩm | REF_OWNER |
| N06 | SP_REF / T_PRODUCT_TEXT | Text entity giả lập | Identifier sản phẩm và LANG | REF_OWNER |
| N07 | SP_FIN / D_PRODUCT_LOCAL | Dimension cục bộ dùng nguồn tham chiếu | Cùng khóa sản phẩm; chọn ngữ cảnh text | FIN_MODEL |
| N08 | SP_FIN / AM_DOC_MARGIN | Analytic model, ứng viên O1 | Fact source N04; kết quả theo các chiều được yêu cầu | FIN_ANALYTICS |
| N09 | SP_FIN / V_DOC_DETAIL | View relational, ứng viên O2 | Một dòng chứng từ; amount/currency/khóa/cờ thiếu text | FIN_MODEL |
| N10 | SP_FIN / V_DOC_CONTROL | View kiểm soát nội bộ, O3 | Một dòng COMPANY/CURR trong cùng persona và checkpoint | FIN_CONTROL |
| N11 | SP_FIN / ER_DOC_MAP | E/R model minh họa tập fact/dimension/text | Không phải tập amount đầu ra để cộng | FIN_MODEL |

N11 là hiện vật tổ chức cách hiểu quan hệ, không nằm trong chuỗi tính tiền như một fact mới. N01–N07 không được liệt kê thành interface ngoài cho nhà phân tích chỉ vì có trong danh mục. Mỗi đối tượng nội bộ cần chủ trách nhiệm, nhưng không cần tạo thêm một đầu ra khách hàng cho nó.

Trong thiết kế, FIN_OWNER xác nhận NET/COST và dấu; FIN_STEWARD xác nhận định nghĩa MARGIN_RATE và ngoại lệ P99; CORE_OPERATOR chịu checkpoint S1; ACCESS_OWNER xác nhận U_A/U_AB trên từng đường tiêu thụ. Các nhãn này là vai trò của tình huống, không phải tên người thật hoặc role kỹ thuật SAP đã được cấp.

### 5.2. Sơ đồ luồng có ba đầu ra

```mermaid
flowchart LR
    subgraph CORE["SP_CORE - vùng nguồn tin cậy, DESIGNED"]
        A["N01 T_DOC_S1: checkpoint giả lập"] -->|"lọc hợp đồng và bảo vệ theo thiết kế"| B["N02 V_DOC_SCOPE"]
    end
    subgraph REF["SP_REF - chủ dữ liệu sản phẩm"]
        D["N05 D_PRODUCT"] -.->|"quan hệ text theo identifier"| T["N06 T_PRODUCT_TEXT"]
    end
    subgraph FIN["SP_FIN - mô hình báo cáo, DESIGNED"]
        C["N03 V_DOC_INPUT"] -->|"giữ grain dòng"| F["N04 V_DOC_FACT"]
        F -.->|"association sản phẩm"| L["N07 D_PRODUCT_LOCAL"]
        F -->|"nguồn phân tích"| AM["N08 AM_DOC_MARGIN - O1"]
        F -->|"chiếu cột hợp đồng, text vi có kiểm soát"| VD["N09 V_DOC_DETAIL - O2"]
        F -->|"gộp COMPANY và CURR"| VC["N10 V_DOC_CONTROL - O3 nội bộ"]
        ER["N11 ER_DOC_MAP: tài liệu quan hệ"] -.-> F
        ER -.-> L
    end
    B -->|"C_DOC1: tham chiếu đã được duyệt"| C
    D -->|"C_REF1: dữ liệu chiều tối thiểu"| L
    T -->|"C_REF1: ngữ cảnh text"| L
    AM --> SAC["Consumer analytic được hỗ trợ, chưa chạy"]
    VD --> AUD["Consumer đối soát chi tiết được duyệt, chưa chạy"]
    VC --> EVID["Bằng chứng nội bộ, không phân phối ngoài"]
```

Sơ đồ là **bản đồ logic**, không phải ảnh xuất từ tenant. Chính sách trên N02 được mô tả như một điều kiện hợp đồng, không chứa bảng quyền thật. Từ hình chỉ suy được nơi ta dự kiến đặt trách nhiệm; cần bằng chứng riêng mới khẳng định dòng bị giới hạn đúng khi chạy.

Một sơ đồ tối giản hơn chỉ giữ N03–N10 cũng hợp lệ cho buổi trao đổi với nhà phân tích, nếu giữ liên kết đến danh mục và ghi SP_CORE/SP_REF là ranh giới tham chiếu. Không xóa các nguồn đó rồi ghi “mọi dữ liệu do SP_FIN sở hữu”. Mức chi tiết có thể thay đổi theo audience, còn danh tính object và giới hạn kết luận không được đổi.

### 5.3. Đặc tả quan hệ đi kèm E/R model

Không dùng hình E/R làm nơi duy nhất chứa điều kiện ghép. Với mô hình này, sổ quan hệ cần ghi:

| Quan hệ | Kiểu trong hồ sơ | Mapping và giả định | Bằng chứng phải có |
|---|---|---|---|
| N04 → N07 | Fact liên hệ dimension sản phẩm | SOURCE/CLIENT/PRODUCT map đủ khóa dimension; dự kiến nhiều fact tới tối đa một sản phẩm | Kiểm duy nhất dimension, thiếu P99 và không nhân khóa fact |
| N07 → text của N06 | Dimension liên hệ text | Map đủ identifier sản phẩm; ngữ cảnh ngôn ngữ vi; kiểm logic theo loại object thực tế | P01–P03 có một text vi, P99 thiếu; không trộn vi/en |
| N03 → N04 | Luồng dữ liệu, không phải quan hệ master data | Projection/semantics giữ khóa và amount | So tập khóa, số lần xuất hiện, amount/currency từng dòng |
| N04 → N08 | Sử dụng fact source | NET/COST cộng được trong cùng currency; tỷ lệ từ các tổng | Drill theo công ty/sản phẩm, total và mẫu 0 |
| N04 → N10 | Aggregation nghiệp vụ | COMPANY/CURR trong cùng năm/kỳ/snapshot/persona | Nhóm đủ, không trộn phạm vi và không coi số nhóm là số chứng từ |

P99 không có đối tác dimension. Hợp đồng chấp nhận đầu ra fact đúng, giữ cờ thiếu; **không** chấp nhận kết luận “danh mục sản phẩm đầy đủ”. Nếu công cụ/thiết kế thực tế làm fact mất P99 khi dùng chiều, phải ghi lỗi hoặc giới hạn chứ không đổi chuẩn để hình nhìn nhất quán.

Phân biệt “tối đa một đối tác” với “chắc chắn một đối tác”. Fixture có P99, nên không được khai báo bắt buộc tồn tại cho mọi khóa chỉ vì ba sản phẩm còn lại khớp. Cũng không dùng `DISTINCT` ở cuối để che một phép ghép text đã nhân dòng.

### 5.4. Sổ đầu ra được phép

Sổ này là phần người nhận dùng nhiều nhất. Tên N08/N09/N10 trỏ về danh mục, tránh ba cách viết khác nhau cho cùng object.

| OUTPUT_ID | Object và câu hỏi được trả lời | Grain và measure | Consumer/audience trong hợp đồng | Trạng thái và điều chưa có |
|---|---|---|---|---|
| O1 | N08 AM_DOC_MARGIN: NET/COST/MARGIN theo các chiều | Query-dependent theo chiều chọn; tỷ lệ từ tổng cùng currency | Nhà phân tích qua đường analytic live tương thích đã duyệt | Thiết kế; chưa xác minh tenant, connection, identity và báo cáo |
| O2 | N09 V_DOC_DETAIL: những dòng nào giải thích số? | Một dòng theo khóa chứng từ đầy đủ; amount/currency có dấu; text/cờ thiếu | Người đối soát chi tiết có phạm vi U_A hoặc U_AB tương ứng | Thiết kế relational; chưa bật expose thật, chưa chọn connector runtime |
| O3 | N10 V_DOC_CONTROL: số kiểm soát của cùng lát dữ liệu | COMPANY/CURR; số dòng, khóa/chứng từ, tổng có dấu và phần thiếu | FIN_CONTROL nội bộ, đúng persona | Không phải API khách hàng; chưa có query/log thực |

O1 và O2 không tự có cùng schema hoặc cùng số dòng. O1 có thể trả bốn nhóm COMPANY/CURR khi U_AB chọn đúng các chiều đó; O2 có chín dòng. So 4 với 9 rồi kết luận mất năm giao dịch là nhầm grain. Cách so hợp lệ là dùng measure cùng ngữ nghĩa tại cùng nhóm và dùng O2 hoặc bằng chứng chi tiết khác để kiểm mức dòng đã cam kết.

O2 không được chứa identifier người dùng, thông tin chính sách nội bộ hoặc cột nhạy cảm không cần thiết chỉ vì tiện debug. Khi so quyền, gói giữ tham chiếu persona và kết quả thuộc phạm vi được duyệt, không đưa toàn bộ bảng gán quyền vào file cho mọi nhà phân tích.

### 5.5. Hợp đồng cột và chỉ tiêu của đầu ra

| Trường/measure | Ý nghĩa và nguồn | Quy tắc khi đổi grain | Điều không được làm |
|---|---|---|---|
| Khóa dòng O2 | Nguồn/client/ledger/công ty/năm/chứng từ/item | Giữ nguyên chuỗi và phạm vi, kể cả 0 đầu nếu nguồn có | Ghép theo DOCUMENT hoặc amount vì nhìn có vẻ duy nhất |
| COMPANY | Công ty trên chứng từ được phép | Chiều nhóm; bỏ khỏi query chỉ khi tổng được phép theo currency | Dùng tên hiển thị thay chính sách quyền |
| PRODUCT | Mã sản phẩm, giữ P99 | Chiều; thiếu text vẫn truy được mã | Gộp mọi mã thiếu tên thành một khóa mới không truy vết |
| CURR | Currency của NET/COST | Phải ở group hoặc quy tắc chuyển đổi riêng | Gán nhãn USD cho tổng USD+EUR |
| NET | Amount có dấu từ dòng fixture | SUM trong cùng phạm vi/đơn vị | SUM DISTINCT theo amount hoặc lấy ABS để mất đảo |
| COST | Chi phí có dấu từ cùng dòng | SUM cùng currency; thiếu phải giữ chỉ báo | Thay NULL bằng 0 rồi nói dữ liệu đủ |
| MARGIN | NET − COST | Từ thành phần tương thích, đối chiếu cả dòng và nhóm | Dùng GROSS hoặc công thức khác nhưng giữ nhãn cũ |
| MARGIN_RATE | Tổng margin chia tổng net | Tính lại ở mỗi ngữ cảnh; mẫu 0 chưa xác định | SUM/AVG các phần trăm hiển thị hoặc đổi NULL thành 0% |
| LINE_COUNT | Số dòng đóng góp | Cộng được nếu các nhóm phân hoạch, không chồng lấn | Đếm số dòng visual làm số chứng từ |
| DOCUMENT_COUNT | Distinct theo khóa chứng từ đầy đủ | Đếm lại theo ngữ cảnh; không giả định cộng được | Chỉ đếm DOCUMENT hoặc cộng subtotal distinct tùy ý |
| MISSING_TEXT | Cờ/đếm chất lượng mô tả | Giữ ở O2; tổng số dòng thiếu tại nhóm nếu cần | Bỏ dòng thiếu để mô tả đạt 100% |

Nếu O1 chỉ có số chứng từ của từng nhóm mà không có đủ ngữ nghĩa distinct tổng, sổ phải ghi hạn chế đó. Không tự tạo measure đếm bằng số dòng đã tổng hợp. Tương tự, không hứa mọi dimension đều được đưa ra O1: danh sách thuộc tính được công bố phải được xác nhận trong analytic model và đường tiêu thụ thực.

### 5.6. Ba quyết định thiết kế và nhánh ngoại lệ

**Quyết định 1: tách đầu ra phân tích khỏi đầu ra truy chứng từ.** O1 phục vụ thay đổi chiều và tính tỷ lệ; O2 giữ grain dòng và khóa. Tách như vậy tránh việc nhà phân tích lấy view phẳng rồi mặc nhiên tái dựng mọi quy tắc analytic. Hai đầu ra phải dùng chung hợp đồng nguồn, không trở thành hai định nghĩa doanh thu khác nhau.

**Quyết định 2: sổ đầu ra gắn với audience và đường chạy, không chỉ với object.** Cùng N09 được đọc dưới U_A và U_AB có hai tập dòng hợp lệ. Một bản detail rộng không thể lọc lại local rồi dùng làm bằng chứng rằng đường U_A được bảo vệ đúng. Bằng chứng quyền phải đi theo danh tính thực thi đã duyệt.

**Quyết định 3: giữ ngoại lệ P99 và số liệu chuẩn ở nhiều mức.** L05/200 USD và COST 130 phải còn nguyên trong tổng A100. Tên thiếu là một vấn đề master data; xóa L05 tạo một báo cáo “đủ tên” nhưng NET chỉ còn 1200 USD. Vì vậy hồ sơ chấp nhận tính đúng fact có điều kiện, chưa chấp nhận phân tích sản phẩm đầy đủ.

**Nhánh ngoại lệ:** nếu mục tiêu yêu cầu mọi dòng có dimension/text, P99 làm cửa đó chưa đạt; chuyển REF_OWNER. Nếu chưa có danh tính nguồn, cửa quyền UNKNOWN dù các số kỳ vọng khớp. Nếu checkpoint cũ hơn chính sách, giữ số để điều tra và đánh dấu stale, không đổi timestamp thành lúc mở tài liệu. Các ngoại lệ này độc lập, không bù cho nhau.

### 5.7. Gói đầu ra và tiêu chí chấp nhận đầu-cuối

Sản phẩm của case là gói MAP-10/V1: danh mục N01–N11, sơ đồ có chú giải, sổ quan hệ, sổ O1–O3, hợp đồng cột, bridge và phiếu O2 đã điền ở mục 8.2. Ba quyết định và nhánh ngoại lệ ở mục 5.6 giải thích vì sao gói tách đầu ra analytic, detail và kiểm soát nội bộ. Oracle mục 7 chỉ kiểm phần tính toán và tham chiếu; người nhận dùng các thành phần còn lại để biết phải lấy bằng chứng nào trên đúng đường đã được phép.

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra bắt buộc và quyết định (Then) |
|---|---|---|
| MAP-10/V1, S1, U_A và ngữ cảnh tháng kiểm soát | So danh mục–sơ đồ–sổ đầu ra rồi đối chiếu O2 và các nhóm O1/O3 | O1/O2/O3 trỏ N08/N09/N10; O2 có đúng L01–L06, mỗi khóa một lần, 6 dòng/5 chứng từ; O1/O3 ở COMPANY/CURR có A100/USD 1400/850/550 và A100/EUR 500/350/150. Chỉ nhận phần thiết kế và kỳ vọng fixture, chưa ghi runtime PASS |
| Cùng V1/S1, U_AB và chỉ bỏ chiều COMPANY ở O1 | So nhóm O1 với tổng hợp độc lập từ 9 dòng/8 chứng từ O2 | Đủ bốn nhóm COMPANY/CURR ở O3; khi chỉ giữ CURR, O1 có USD 1950/1180/770, rate 770/1950, và EUR 600/420/180, rate 30%. Không trộn tiền, không cộng tỷ lệ hay dùng số nhóm thay số chứng từ |
| Ca riêng O2 của U_A mất L04 hoặc inner join loại L05/P99 | Kiểm tập khóa trước khi tin tổng hay mức đầy đủ mô tả | Mất L04 phải thất bại độ phủ dù tiền khớp; mất P99 phải thất bại giữ fact với USD 1200/720/480. Giữ P99 đúng thì còn ngoại lệ text, chưa được gọi danh mục đầy đủ |
| Inventory trỏ sai object, lineage bị giới hạn hoặc quan sát lúc 09:40 với nguồn 09:00 | Rà cổng cấu trúc, phạm vi bằng chứng và tuổi nguồn riêng | Chặn bàn giao khi object không thống nhất; giữ UNKNOWN cho metadata/identity chưa xác nhận; giữ STALE ở tuổi 40 phút vượt ngưỡng 30. Không sửa tên/mốc thời gian hoặc mở quyền để làm gói đạt |

Các hàng là các lượt độc lập. Nếu đã có runtime được phép, lưu expected và observed theo từng output, persona, object/version và mốc nguồn; không thay bảng kỳ vọng bằng số giả lập rồi ký nhận hệ thống. Nếu chỉ được nhận nhóm của O1, chỉ kết luận mức nhóm đó và giữ cam kết chi tiết ở trạng thái còn chờ bằng chứng hợp lệ.

## 6. Đối chiếu từ mô hình tới ba đầu ra

### 6.1. Bridge số dòng, khóa và amount

Bridge phải nói rõ nơi đã áp phạm vi persona. Không bắt mọi node có chín dòng bằng cách bỏ các ranh giới từ trước khi so.

| Điểm quan sát logic | Phạm vi | Số dòng/kết quả kỳ vọng | NET/COST theo currency | Giới hạn đọc kết quả |
|---|---|---|---|---|
| Fixture N01 | Toàn bảng 14 dòng | 14 dòng nguyên mẫu | Không dùng một tổng ngoài hợp đồng để nghiệm thu O1 | Chứa dòng ngoài kỳ/trạng thái/checkpoint/quyền |
| Bộ lọc hợp đồng trước persona | L01–L10 | 10 dòng | USD 2850/1720; EUR 600/420 | Còn C300, không là chuẩn cho U_AB |
| N03/N04 theo U_A | L01–L06 | 6 dòng/6 khóa/5 chứng từ | USD 1400/850; EUR 500/350 | Cần xác minh chính đường danh tính nếu chạy thật |
| N03/N04 theo U_AB | L01–L09 | 9 dòng/9 khóa/8 chứng từ | USD 1950/1180; EUR 600/420 | Không cộng tiền tệ |
| O2 đúng, U_AB | Cùng chín khóa, text vi | 9 dòng, một dòng thiếu text | Giữ đúng mọi amount/currency; tổng như trên | Đủ fact không chứng minh text đầy đủ |
| O3, U_AB | COMPANY/CURR | 4 nhóm | Bốn hàng chuẩn ở mục 4.3 | Bốn nhóm không phải bốn chứng từ |
| O1, U_AB chọn COMPANY/CURR | Cùng ngữ cảnh | 4 nhóm nếu hiện các nhóm có dòng | Measure đối chiếu O3 | Hành vi hide/unbooked cần chốt nếu công cụ có thêm lựa chọn |
| O1, U_AB chỉ CURR | Bỏ chiều COMPANY hợp lệ | 2 nhóm | USD 1950/1180/770; EUR 600/420/180 | Tỷ lệ tính lại từ thành phần |

Tổng USD trước persona 2850 gồm C300/900, nên chênh so U_AB là 900. Không kết luận mất dữ liệu ở SP_FIN chỉ vì một preview vùng nguồn có tổng lớn hơn. Cần so đúng phạm vi, cùng checkpoint và grain trước khi tìm lỗi công thức.

### 6.2. Trace một cột, một dòng và một tổng

Ví dụ trace NET:

1. **Cột:** N01.NET → N02.NET → N03.NET → N04.NET → measure NET của O1 và cột NET của O2. Contract không quy đổi hoặc đổi dấu.
2. **Dòng:** L05 tương ứng SYN/100/0L/A100/2026/D004/10, P99, USD, NET 200 và COST 130. Dòng qua O2 vẫn nguyên khóa, có MISSING_TEXT; không tạo mã sản phẩm mới.
3. **Tổng:** L05 đóng góp 200 vào A100/USD = 1400 và USD U_AB = 1950. Nếu drill theo PRODUCT, một nhóm P99/200 phải giải thích được phần này.
4. **Tỷ lệ:** margin L05 là 70; tỷ lệ riêng 35%. Không lấy 35% cộng vào tỷ lệ các sản phẩm để ra tỷ lệ công ty. Tỷ lệ A100/USD phải dùng 550/1400.

Nếu chỉ có lineage cột tới NET, ta vẫn chưa biết L05 có bị mất khi dùng dimension hay không. Cần phép kiểm khóa/dòng và phân bổ. Ngược lại, một tổng 1950 khớp cũng chưa chứng minh mỗi khóa đúng vì hai delta có thể bù nhau.

### 6.3. Các biến thể độc lập làm lộ sơ đồ hoặc inventory sai

Mỗi ca dưới đây bắt đầu từ fixture gốc hoặc output đúng được nói rõ, không cộng dồn.

| Ca | Thay đổi giả lập | Kết quả có thể quan sát | Kết luận tài liệu và dữ liệu |
|---|---|---|---|
| M10-01 | U_A mất L04 bằng 0 ở O2 | 5 dòng/4 chứng từ, tổng tiền vẫn 1400 USD/500 EUR | Thiếu khóa; không đạt chi tiết dù net khớp |
| M10-02 | U_A bỏ P99 do inner join dimension | Mất L05; USD NET/COST còn 1200/720 | Sai hợp đồng giữ fact; ngoại lệ text bị biến thành mất doanh thu |
| M10-03 | U_A join text cả vi/en | 11 dòng; USD 2600/1570, EUR 1000/700 | Nhân dòng ở phép làm giàu; cardinality/sơ đồ phải phản ánh lỗi, không dùng DISTINCT amount |
| M10-04 | U_A L01 NET +25, L02 NET −25 | Tổng NET không đổi; hai amount sai | Absolute delta = 50 USD; từ chối mức dòng |
| M10-05 | O1 đọc S1, O2 ghi nhãn S1 nhưng dùng S0 | Khác checkpoint/nguồn dù một số tổng có thể giống | Chưa là phép đối chiếu cùng hợp đồng |
| M10-06 | U_A được thêm L07/B200 | USD NET thêm 600, khóa ngoài chính sách | Dừng đọc/phân phối; chuyển ACCESS_OWNER, không tự điều tra rộng |
| M10-07 | O2 lặp L02 | 7 dòng nhưng 6 khóa, USD NET thêm 300 | Kiểm tần suất khóa trước so amount |
| M10-08 | L05.COST = NULL | Có sáu dòng nhưng một chi phí chưa biết | Chưa công bố margin/tỷ lệ đầy đủ; không bù bằng 0 |
| M10-09 | O1 sum phần trăm nhóm thay tỷ lệ tổng | Tiền có thể vẫn đúng | Hợp đồng measure không đạt, cần kiểm ở từng grain |
| M10-10 | Sổ O2 trỏ N04, sơ đồ trỏ N09 | Không thống nhất object dùng để đối soát | Chặn bàn giao inventory dù fixture đúng |
| M10-11 | Thiếu quyền mở nguồn trong lineage | Một node Unauthorized | Ghi phạm vi metadata thiếu; không ghi không có dependency |
| M10-12 | Quan sát 09:40 nhưng nguồn vẫn 09:00 | Tuổi nguồn 40 phút, vượt 30 | STALE theo chính sách tình huống, không phải SAP bị lỗi mặc định |

M10-03 tính vì năm dòng U_A có sản phẩm P01/P02/P03 được nhân đôi; L05/P99 còn một. USD đúng gồm 1200 của các dòng có text và 200 của P99; nhân phần đầu cho 2400 rồi thêm 200 thành 2600. EUR/L06 nhân từ 500 thành 1000. Số 11 giải thích được bằng `5 × 2 + 1`, không phải một hệ số chung nhân mọi dòng.

## 7. Oracle cục bộ để tự kiểm phần số và cấu trúc

Đoạn JavaScript sau chạy trên hằng số, không kết nối SAP và không tạo file. Nó kiểm fixture, persona, nhóm, biến thể và liên kết output–object. Đây là oracle tham chiếu của bài, không mô phỏng đầy đủ engine ngữ nghĩa, SQL optimizer hoặc DAC. Có thể chạy bằng JavaScript/Node được phép; kết quả thành công chỉ chứng minh các phép kiểm bên trong chương trình trên fixture này.

```javascript
const columns = ["id","company","year","period","doc","item","product","state","snapshot","currency","net","cost"];
const fixture = [
 ["L01","A100",2026,"011","D001","10","P01","POSTED","S1","USD",1000,600],
 ["L02","A100",2026,"011","D001","20","P02","POSTED","S1","USD",300,180],
 ["L03","A100",2026,"011","D002","10","P01","POSTED","S1","USD",-100,-60],
 ["L04","A100",2026,"011","D003","10","P03","POSTED","S1","USD",0,0],
 ["L05","A100",2026,"011","D004","10","P99","POSTED","S1","USD",200,130],
 ["L06","A100",2026,"011","D005","10","P02","POSTED","S1","EUR",500,350],
 ["L07","B200",2026,"011","D001","10","P01","POSTED","S1","USD",600,360],
 ["L08","B200",2026,"011","D006","10","P03","POSTED","S1","USD",-50,-30],
 ["L09","B200",2026,"011","D007","10","P02","POSTED","S1","EUR",100,70],
 ["L10","C300",2026,"011","D008","10","P01","POSTED","S1","USD",900,540],
 ["L11","A100",2026,"010","D009","10","P01","POSTED","S1","USD",70,42],
 ["L12","A100",2026,"011","D010","10","P01","DRAFT","S1","USD",80,48],
 ["L13","A100",2025,"011","D011","10","P02","POSTED","S1","USD",90,54],
 ["L14","A100",2026,"011","D012","10","P02","POSTED","S0","USD",40,24]
].map(v => Object.fromEntries(columns.map((c,i) => [c,v[i]])));
const allowed = { U_A:["A100"], U_AB:["A100","B200"], U_NONE:[] };
const expectedProducts = new Set(["P01","P02","P03"]);
function assert(ok, label) { if (!ok) throw new Error(label); }
function eq(a,b,label) { assert(JSON.stringify(a)===JSON.stringify(b),label); }
function key(r) {
 return JSON.stringify(["SYN","100","0L",r.company,r.year,r.doc,r.item]);
}
function documentKey(r) {
 return JSON.stringify(["SYN","100","0L",r.company,r.year,r.doc]);
}
function inContract(r) {
 return r.year===2026 && r.period==="011" && r.state==="POSTED" && r.snapshot==="S1";
}
function scope(persona) {
 assert(Object.hasOwn(allowed,persona),"unknown persona");
 return fixture.filter(r => inContract(r) && allowed[persona].includes(r.company));
}
function cents(n) {
 assert(typeof n==="number" && Number.isFinite(n),"unknown amount");
 const c=Math.round(n*100);
 assert(Number.isSafeInteger(c),"unsafe amount");
 assert(Math.abs(n*100-c)<1e-7,"fixture scale");
 return c;
}
function checkRows(rows) {
 const keys=new Set();
 for(const r of rows) {
  assert([r.company,r.year,r.doc,r.item,r.currency].every(v=>v!==null && v!==undefined && v!==""),"missing key/unit");
  assert(!keys.has(key(r)),"duplicate line key"); keys.add(key(r));
  cents(r.net); cents(r.cost);
 }
}
function controls(rows, dimensions=["company","currency"]) {
 checkRows(rows);
 const groups=new Map();
 for(const r of rows) {
  const k=JSON.stringify(dimensions.map(d=>r[d]));
  if(!groups.has(k)) groups.set(k,{rows:0,docs:new Set(),net:0,cost:0,absNet:0});
  const g=groups.get(k); g.rows++; g.docs.add(documentKey(r));
  g.net+=cents(r.net); g.cost+=cents(r.cost); g.absNet+=Math.abs(cents(r.net));
 }
 return [...groups.entries()].sort(([a],[b])=>a.localeCompare(b)).map(([k,g])=>({
  group:JSON.parse(k), rows:g.rows, documents:g.docs.size,
  net:g.net/100, cost:g.cost/100, margin:(g.net-g.cost)/100,
  absNet:g.absNet/100, rate:g.net===0?null:(g.net-g.cost)/g.net
 }));
}
function compare(expected,observed) {
 checkRows(expected); checkRows(observed);
 const a=new Map(expected.map(r=>[key(r),r]));
 const b=new Map(observed.map(r=>[key(r),r]));
 const missing=[...a.keys()].filter(k=>!b.has(k));
 const extra=[...b.keys()].filter(k=>!a.has(k));
 let changed=0; const absNetDelta=new Map();
 for(const [k,e] of a) if(b.has(k)) {
  const o=b.get(k);
  const sameContext=["period","state","snapshot","product","currency"].every(c=>e[c]===o[c]);
  const moneyEqual=cents(e.net)===cents(o.net) && cents(e.cost)===cents(o.cost);
  if(!sameContext || !moneyEqual) changed++;
  if(e.currency===o.currency) absNetDelta.set(e.currency,
   (absNetDelta.get(e.currency)??0)+Math.abs(cents(e.net)-cents(o.net)));
 }
 return {missing:missing.length,extra:extra.length,changed,
  absNetDeltaByCurrency:Object.fromEntries([...absNetDelta.entries()]
   .sort(([a],[b])=>a.localeCompare(b)).map(([c,v])=>[c,v/100]))};
}
function mustThrow(f,label) { let hit=false; try { f(); } catch { hit=true; } assert(hit,label); }
const A=scope("U_A"), AB=scope("U_AB");
eq([fixture.length,fixture.filter(inContract).length,A.length,AB.length],[14,10,6,9],"scopes");
eq([new Set(A.map(documentKey)).size,new Set(AB.map(documentKey)).size],[5,8],"documents");
const simple=rows=>controls(rows).map(g=>[...g.group,g.rows,g.documents,g.net,g.cost,g.margin]);
eq(simple(A),[["A100","EUR",1,1,500,350,150],["A100","USD",5,4,1400,850,550]],"A groups");
eq(simple(AB),[["A100","EUR",1,1,500,350,150],["A100","USD",5,4,1400,850,550],["B200","EUR",1,1,100,70,30],["B200","USD",2,2,550,330,220]],"AB groups");
const currencyGroups=controls(AB,["currency"]);
eq(currencyGroups.map(g=>[...g.group,g.net,g.cost,g.margin]),[["EUR",600,420,180],["USD",1950,1180,770]],"currency totals");
assert(Math.abs(currencyGroups.find(g=>g.group[0]==="USD").rate-770/1950)<1e-12,"ratio of totals");
eq(controls(scope("U_NONE")),[],"empty is not zero row");
eq(controls(A.filter(r=>r.product==="P03"))[0].rate,null,"zero denominator");
eq(compare(A,A),{missing:0,extra:0,changed:0,absNetDeltaByCurrency:{EUR:0,USD:0}},"baseline");
const missingZero=A.filter(r=>r.id!=="L04");
eq(compare(A,missingZero),{missing:1,extra:0,changed:0,absNetDeltaByCurrency:{EUR:0,USD:0}},"missing zero");
const lostDimension=A.filter(r=>expectedProducts.has(r.product));
eq(controls(lostDimension).find(g=>g.group[1]==="USD").net,1200,"inner join loses P99");
const fanout=A.flatMap(r=>expectedProducts.has(r.product)?[{...r,lang:"vi"},{...r,lang:"en"}]:[{...r,lang:null}]);
eq([fanout.length,fanout.filter(r=>r.currency==="USD").reduce((s,r)=>s+r.net,0),fanout.filter(r=>r.currency==="EUR").reduce((s,r)=>s+r.net,0)],[11,2600,1000],"text fanout");
mustThrow(()=>checkRows(fanout),"duplicate keys caught before totals");
const compensated=A.map(r=>({...r,net:r.net+(r.id==="L01"?25:r.id==="L02"?-25:0)}));
eq(compare(A,compensated),{missing:0,extra:0,changed:2,absNetDeltaByCurrency:{EUR:0,USD:50}},"compensation");
const outside=[...A,fixture.find(r=>r.id==="L07")];
eq(compare(A,outside).extra,1,"outside scope");
mustThrow(()=>checkRows([...A,A[1]]),"retry duplicate");
mustThrow(()=>controls(A.map(r=>r.id==="L05"?{...r,cost:null}:r)),"missing cost");
const objects=["N01","N02","N03","N04","N05","N06","N07","N08","N09","N10","N11"];
const outputs=[{id:"O1",object:"N08",grain:"QUERY",audience:"ANALYST"},{id:"O2",object:"N09",grain:"LINE",audience:"AUDIT"},{id:"O3",object:"N10",grain:"COMPANY_CURRENCY",audience:"INTERNAL"}];
assert(new Set(objects).size===objects.length,"object identifiers unique");
assert(new Set(outputs.map(o=>o.id)).size===outputs.length,"output identifiers unique");
assert(outputs.every(o=>objects.includes(o.object)),"output points to known object");
eq(outputs.map(o=>[o.id,o.object]),[["O1","N08"],["O2","N09"],["O3","N10"]],"inventory links");
const sourceAsOf=Date.parse("2026-12-01T09:00:00+07:00");
eq((Date.parse("2026-12-01T09:25:00+07:00")-sourceAsOf)/60000,25,"source age baseline");
eq((Date.parse("2026-12-01T09:40:00+07:00")-sourceAsOf)/60000,40,"source age stale");
console.log("MAP-10 fixture, variants and inventory assertions: PASS");
```

`compare` không “sửa” observed. Nó yêu cầu khóa duy nhất trước, phân loại thiếu/thừa, rồi so thuộc tính và amount. Absolute delta được trả riêng theo từng currency, không cộng USD với EUR thành một số. Nếu currency của hai phía một khóa khác nhau, ca đã thất bại ngữ cảnh và không được coi việc thiếu delta số học cho cặp đó là đạt. Chương trình không thay các cửa schema, quyền, text/hierarchy, freshness hoặc kiểm thử connector thật.

Danh sách `objects` chỉ kiểm nhất quán tham chiếu ID trong tình huống. Nó không chứng minh một object thực có type đúng, đã expose hoặc được deploy. Trong thực tế, từng ID phải được đối chiếu với object metadata được phép xem và phiên bản tương ứng, không tạo tên hợp lệ trong bảng rồi coi như đã tìm thấy object.

## 8. Thu bằng chứng và bàn giao mà không biến tài liệu thành triển khai

### 8.1. Trình tự lập gói

1. **Chốt phạm vi sản phẩm:** câu hỏi, kỳ, audience, mức bảo đảm và phần không nhận. Ghi MAP-10/V1 và hai persona trước khi vẽ.
2. **Lập danh mục bằng định danh:** phân biệt object nội bộ với ứng viên đầu ra; ghi type, space và chủ trách nhiệm. Không đọc thêm vùng không được phép chỉ để làm danh mục đầy hơn.
3. **Vẽ hai góc nhìn:** luồng từ nguồn đến O1/O2/O3; quan hệ fact–dimension–text kèm sổ mapping. Chú giải cạnh và trạng thái thiết kế rõ ràng.
4. **Điền sổ đầu ra:** mỗi output có grain, contract cột/measure, consumer/identity, freshness và trạng thái bằng chứng. Không chỉ ghi URL hoặc tên báo cáo.
5. **Tính chuẩn fixture:** dùng bảng chứng từ độc lập, kiểm khóa, số dòng, dấu/currency, nhóm và tỷ lệ. Giữ P99 và dòng 0.
6. **Liên kết bằng chứng quan sát nếu có:** ảnh metadata/lineage và kết quả được phép đọc, đúng object/version/persona. Trường chưa có thì ghi chưa kiểm, không dùng số giả lập thay.
7. **Chốt ngoại lệ và người nhận:** FIN_OWNER nhận định nghĩa; REF_OWNER nhận text P99; ACCESS_OWNER nhận cổng danh tính; CORE_OPERATOR nhận checkpoint. Chỉ gửi hiện vật đúng audience được duyệt.

Bài này không cung cấp lịch deploy hoặc thao tác sửa dependency. Kiểm phụ thuộc trước triển khai là một công việc khác. Ở đây, đồ thị giúp người nhận hiểu **mô hình và danh sách đầu ra đang được bàn giao**, còn deploy, publish, share thực hoặc cấp quyền phải theo quy trình và ủy quyền riêng.

### 8.2. Phiếu bằng chứng cho một output

```text
PACKAGE_ID: MAP-10/V1
OUTPUT_ID: O2
ENV_REF: LAB-DESIGN
OBJECT_REF: SP_FIN / V_DOC_DETAIL / relational view
REFERENCE_NODE: N09
PURPOSE: Giải thích số bằng các dòng chứng từ được phép
GRAIN: SYN/100/0L/COMPANY/YEAR/DOCUMENT/ITEM trong S1
PERSONA: U_A
EXPECTED_KEYS: L01-L06, mỗi khóa một lần
EXPECTED_COUNTS: 6 dòng, 5 chứng từ
EXPECTED_MONEY: USD NET/COST/MARGIN 1400/850/550; EUR 500/350/150
EXCEPTION: L05/P99 thiếu text, giữ nguyên 200/130 USD
SOURCE_AS_OF: 2026-12-01T09:00:00+07:00
REVIEW_AT: 2026-12-01T09:25:00+07:00
FRESHNESS_POLICY: 30 phút, do tình huống quy định
DESIGN_EVIDENCE: danh mục N09, sơ đồ luồng và hợp đồng cột của gói V1
CALCULATION_EVIDENCE: oracle trên hằng số và đối chiếu bảng fixture
RUNTIME_METADATA: chưa có
RUNTIME_IDENTITY: chưa xác minh
RUNTIME_RESULTS: chưa chạy
DECISION: đủ hồ sơ thiết kế và chuẩn tính; chưa nghiệm thu O2 trong SAP
OWNERS: FIN_OWNER, FIN_MODEL, ACCESS_OWNER và CORE_OPERATOR theo trách nhiệm
```

Phiếu không chứa password, token, connection string hoặc bảng gán quyền thật. “RUNTIME_IDENTITY: chưa xác minh” là giới hạn trọng yếu của kết luận, không phải một ghi chú có thể bỏ khi gửi cho người phê duyệt.

### 8.3. Ma trận xác nhận của gói mẫu

| Cửa | Kết quả hiện có trong bài | Còn cần nếu chuyển sang sandbox được phép |
|---|---|---|
| Cấu trúc tài liệu | N01–N11, O1–O3 và tham chiếu khớp đặc tả | So với inventory thật trong phạm vi được xem |
| Ngữ nghĩa | NET/COST/MARGIN/currency/grain/tỷ lệ đã được viết rõ | Business owner xác nhận nguồn/ý nghĩa và cấu hình measure |
| Số học fixture | Oracle và bảng chuẩn có thể kiểm cục bộ | Query output thật cùng bộ số đã được phê duyệt |
| Mô tả sản phẩm | P99 được giữ với ngoại lệ | REF_OWNER xử lý hoặc chấp nhận ngoại lệ theo hợp đồng |
| Quyền và identity | Persona mô phỏng, chính sách được nêu | Effective identity và allow/deny của đúng đường đọc |
| Thời gian | Mốc S1 và tuổi nguồn 25 phút tính được | Mốc nguồn/lần tải được chấp nhận của dữ liệu đang xem |
| Tiêu thụ O1/O2 | Hướng giao diện dự kiến theo loại object | Điều kiện connector/client/host được kiểm thực tế |
| Triển khai | Không thực hiện | Không nằm trong kết luận của bài |

Không gộp các cửa thành một nhãn “PASS tổng thể” khi vẫn thiếu runtime. Có thể nghiệm thu **gói thiết kế** theo các trường bắt buộc, nhưng phải giữ nguyên câu “chưa nghiệm thu sản phẩm trong tenant”. Một kết quả đúng với dữ liệu tổng hợp không chứng minh phiên bản nguồn hoặc danh tính thật đã được cấu hình đúng.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả trong tình huống | Cách sửa có thể kiểm lại |
|---|---|---|
| Chỉ liệt kê tên nghiệp vụ “Doanh thu” | Tên nghiệp vụ không mang type, locator hoặc contract; người nhận không biết N08 analytic hay N09 relational, công thức và grain nào | Dùng OUTPUT_ID trỏ định danh object đủ ENV/SPACE/type/name |
| Gửi một sơ đồ không chú giải | Thiếu chú giải loại cạnh và trạng thái bằng chứng khiến người đọc coi association là join, DESIGNED là DEPLOYED | Ghi loại cạnh, nguồn trạng thái và phạm vi quan sát |
| Đưa mọi object thành output | Nhầm danh mục nội bộ với hợp đồng tiêu thụ khiến nguồn/policy/nội bộ bị hiểu là có thể phân phối | Tách inventory toàn chuỗi với sổ O1–O3 theo audience |
| Ghi E/R model như bảng tiền thứ hai | Nhầm chức năng E/R với fact/analytic khiến consumer tìm amount ở hiện vật quản lý quan hệ | Ghi N11 là sơ đồ/tập thực thể, không là fact output |
| Ghi fact có một đối tác sản phẩm bắt buộc | Áp giả định tồn tại bắt buộc khi fixture có khóa không khớp làm P99 bị loại hoặc ngoại lệ bị giấu | Chốt optionality theo dữ liệu và kiểm giữ L05 |
| Chỉ theo lineage cột NET | Lineage cột không đo sự hiện diện và tần suất khóa, nên không phát hiện mất dòng 0 hoặc nhân text | Kèm trace khóa, số lần xuất hiện và bridge nhiều mức |
| Dùng tên PRODUCT_TEXT làm khóa | Caption không là định danh ổn định; mã thiếu/nhãn trùng bị gộp và mất truy vết | Giữ PRODUCT và khóa nguồn/client; text là mô tả |
| Không ghi currency trong contract | Thiếu đơn vị trong hợp đồng nhóm khiến USD và EUR bị cộng thành 2550 không có nghĩa tiền tệ | Tách nhóm currency hoặc thiết kế chuyển đổi riêng được duyệt |
| Định nghĩa tỷ lệ bằng tổng các tỷ lệ | Tỷ lệ không cộng được; cộng phần trăm nhóm làm tổng theo chiều khác sai dù NET/COST khớp | Ghi rõ tử/mẫu và kiểm lại 770/1950 ở U_AB/USD |
| So bốn nhóm O1 với chín dòng O2 | Nhầm grain nhóm với grain dòng khiến phép so 4 và 9 báo nhầm mất năm giao dịch | So cùng grain, rồi dùng evidence chi tiết cho cam kết dòng |
| Thấy Unauthorized rồi bỏ node khỏi bản đồ | Thiếu quyền quan sát bị diễn giải thành không tồn tại dependency, dẫn đến tuyên bố lineage đầy đủ sai | Giữ ranh giới UNKNOWN và chủ xác nhận, không dò thêm quyền |
| Dùng giờ deploy hoặc giờ mở workbook làm độ mới | Thời điểm thay định nghĩa hoặc mở tệp không phải mốc nguồn; số cũ bị gắn nhãn mới | Ghi SOURCE_AS_OF của snapshot đang xem và tuổi tại giờ kiểm |
| Thấy tất cả fixture test qua rồi ghi SAP đã đạt | Lẫn tầng bằng chứng khiến tính toán hằng số được dùng thay metadata/identity/data chưa kiểm ở SAP | Tách trạng thái thiết kế/tính toán/metadata/identity/data |
| Đổi technical name trong tài liệu nhưng không cập nhật inventory | Thay locator ở một hiện vật nhưng bỏ review chéo khiến O2 và sơ đồ trỏ hai object khác nhau | Dùng ID ổn định trong gói và review chéo mọi tham chiếu |

Một lỗi tài liệu cũng có thể là blocker dù số fixture đúng. Nếu người tiếp nhận không biết phải gọi object nào, họ có thể lấy N04 thay N09 hoặc một phiên bản cùng tên khác. Vì thế nghiệm thu inventory là phần kiểm khả năng sử dụng đúng sản phẩm, không chỉ là việc trình bày đẹp.

## Bài thực hành

Các bài đều dùng MAP-10/V1 và fixture gốc, trừ khi đề nói một biến thể riêng. Không truy cập tenant hoặc dữ liệu thật. Người học nộp bảng trả lời, phép tính và kết luận, không nộp log đăng nhập.

### Bài 1. Sửa một sổ đầu ra chưa đủ định danh

Một dòng sổ ghi: “Doanh thu, view, cho kế toán, cập nhật hằng ngày”. Hãy viết lại dòng O1 hoặc O2 với ít nhất tám dữ kiện có thể kiểm tra. Nêu hai điều bạn không được tự điền là đã xác minh.

<details>
<summary>Tự đối chiếu Bài 1</summary>

Ví dụ O2: LAB-DESIGN / SP_FIN / V_DOC_DETAIL / relational view / N09; mục đích đối soát dòng; grain đầy đủ và S1; U_A được A100; NET/COST/currency và cờ thiếu text; SOURCE_AS_OF 09:00+07:00; chính sách 30 phút; FIN_OWNER/FIN_MODEL/CORE_OPERATOR/ACCESS_OWNER; trạng thái DESIGNED, runtime chưa chạy. Không ghi có connection thật hoặc identity đã đạt chỉ từ hồ sơ. “Hằng ngày” không nói bản đang xem thuộc checkpoint nào hay đã nạp thành công lúc nào.

</details>

### Bài 2. Trace một dòng không có mô tả

Hãy theo L05 từ chứng từ tới O2 và O1 ở mức A100/USD. Tính NET/COST/MARGIN của nhóm nếu một inner join loại P99. Viết quyết định về cửa fact và cửa đầy đủ dimension, không gộp hai cửa.

<details>
<summary>Tự đối chiếu Bài 2</summary>

L05 là SYN/100/0L/A100/2026/D004/10, P99, USD 200/130/70. O2 phải giữ khóa và cờ MISSING_TEXT; O1 có phần đóng góp P99. Loại L05 làm A100/USD còn 1200/720/480 thay vì 1400/850/550; số dòng U_A còn năm, số chứng từ còn bốn. Fact không đạt hợp đồng giữ dòng. Giữ L05 đúng thì có thể nhận tính đúng fact trên fixture nhưng chiều/text vẫn có ngoại lệ, chưa đạt yêu cầu “mọi dòng có mô tả”.

</details>

### Bài 3. Giải thích hai số dòng khác nhau

O2 của U_AB có chín dòng, O1 khi chọn COMPANY/CURR có bốn hàng. Một người kết luận mất năm dòng trong analytic model. Hãy bác bỏ hoặc xác nhận bằng bridge, nêu số chứng từ đúng và một phép thử bổ sung để không chỉ nhìn tổng.

<details>
<summary>Tự đối chiếu Bài 3</summary>

Chín là số dòng chứng từ O2, bốn là số nhóm COMPANY/CURR O1; không có phép trừ hợp lệ để suy mất dòng. U_AB có tám chứng từ theo khóa đầy đủ. So bốn nhóm tiền của O1 với oracle/O3 cùng persona/snapshot; sau đó kiểm đủ chín khóa và amount từng dòng ở O2 hoặc bằng chứng chi tiết được phép. Thử mất L04 bằng 0: tổng tiền không đổi nhưng chỉ còn tám dòng và bảy chứng từ, nên phép kiểm khóa phải phát hiện.

</details>

### Bài 4. Tính tỷ lệ ở tổng và nhận diện lỗi bù trừ

Bỏ COMPANY nhưng giữ CURR cho U_AB. Tính MARGIN_RATE của USD và EUR. Trong một biến thể riêng của U_A, L01.NET tăng 25 và L02.NET giảm 25, các trường khác giữ nguyên. Tổng có đủ để phát hiện không? Viết kết luận mức dòng và mức tổng.

<details>
<summary>Tự đối chiếu Bài 4</summary>

USD có NET/COST/MARGIN = 1950/1180/770, rate khoảng 39.487179%; EUR = 600/420/180, rate 30%. Không SUM/AVG tỷ lệ các công ty. Biến thể riêng có tổng NET và margin không đổi, nhưng hai khóa sai với delta +25 và −25 USD; tổng trị tuyệt đối delta là 50 USD. Có thể nói tổng nhóm khớp trong phép đo này, nhưng mức dòng thất bại; không nghiệm thu chi tiết hoặc toàn gói chỉ từ tổng.

</details>

### Bài 5. Hoàn thiện một hình lineage thiếu quyền và thời gian

Ảnh chụp chỉ thấy N08, N04 và một node Unauthorized; không biết chế độ phân tích. Gói ghi “không có dependency khác, dữ liệu mới 09:40”, trong khi SOURCE_AS_OF là 09:00+07:00. Hãy sửa kết luận và nêu ba bằng chứng còn thiếu mà không đề xuất mở rộng truy cập.

<details>
<summary>Tự đối chiếu Bài 5</summary>

Chưa đủ căn cứ nói không còn dependency: cần chế độ Data/Dependency Analysis, phạm vi/mức mở rộng và xác nhận từ đầu mối được phép đối với node bị khóa. Có thể ghi ảnh chỉ bao phủ phần metadata nhìn thấy dưới danh tính đó. Cần metadata đúng object/version và giới hạn consumer quan sát; phần ngoài quyền giữ UNKNOWN. Tuổi nguồn tại 09:40 là 40 phút, vượt chính sách 30 phút của case; thời điểm chụp không thay SOURCE_AS_OF. Không dùng ảnh này làm runtime data/identity PASS.

</details>

### Bài 6. Lập gói bàn giao một trang có ngoại lệ

Viết kết luận tối đa mười dòng cho người nhận O1/O2: nêu version, hai đầu ra, hai persona, grain, số kiểm soát U_A, ngoại lệ P99, mốc nguồn, cửa đã kiểm và cửa chưa kiểm. Giải thích vì sao O3 không tự trở thành interface ngoài.

<details>
<summary>Tự đối chiếu Bài 6</summary>

Một kết luận phù hợp: “Gói MAP-10/V1 mô tả O1/N08 cho phân tích theo chiều và O2/N09 cho truy chứng từ. U_A giới hạn A100, U_AB giới hạn A100/B200 theo hợp đồng mô phỏng. O2 giữ khóa dòng đầy đủ; O1 trả grain theo query và rate từ tổng cùng currency. U_A có sáu dòng/năm chứng từ, USD 1400/850/550 và EUR 500/350/150. L05/P99 còn nguyên với ngoại lệ thiếu text. S1 có mốc nguồn 09:00+07:00, tại 09:25 tuổi 25 phút. Đã kiểm phần thiết kế và số fixture. Chưa có metadata, identity hay dữ liệu runtime SAP để nghiệm thu sản phẩm. O3/N10 là bằng chứng nội bộ, audience và interface ngoài chưa được phê duyệt.” Không ghi “sẵn sàng sản xuất”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao technical name không đủ để định danh một output xuyên nhiều space hoặc môi trường?
2. E/R model và analytic model khác nhau thế nào trong sổ đầu ra?
3. Một association nhiều–một trên hình có chứng minh dữ liệu chiều duy nhất và đầy đủ không?
4. Lineage cột NET đúng có đủ chứng minh L04/L05 còn nguyên sau mô hình hóa không?
5. Vì sao `DOCUMENT_COUNT` cần ghi ngữ cảnh và không mặc nhiên cộng qua mọi chiều?
6. Một view expose thành công có tự chứng minh quyền, số liệu và mọi semantic measure giống analytic model không?
7. Cần ghi gì khi gói đúng số fixture nhưng identity hoặc checkpoint runtime chưa được xác nhận?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Cần môi trường, space, type và phiên bản/định danh object tương ứng. Cùng tên có thể trỏ nội dung hoặc trạng thái khác.
2. E/R tổ chức tập entity và quan hệ; analytic model là điểm định nghĩa/tiêu thụ phân tích trong thiết kế. Không coi E/R model là một bảng amount hoặc interface báo cáo.
3. Không. Cần kiểm dữ liệu và điều kiện khóa. P99 cho thấy có thể không có đối tác; text đa ngôn ngữ cho thấy một mapping thiếu điều kiện có thể nhân dòng.
4. Không. Lineage cột không đo tập khóa hoặc số lần xuất hiện. Kiểm khóa, amount/currency từng dòng và bridge trước/sau các bước quan trọng.
5. Chứng từ có nhiều item và có thể xuất hiện trong nhiều nhóm. Distinct phải đếm theo khóa đủ phạm vi ở ngữ cảnh được hỏi, không cộng các đếm nhóm chồng lấn.
6. Không. Exposure là một phần khả năng truy cập theo loại object. Cần kiểm riêng interface/client, identity, dữ liệu, grain, measure và chính sách của đúng đường đọc.
7. Tách phần thiết kế/tính toán đạt với các cửa metadata/identity/data/freshness chưa kiểm; giữ ngoại lệ cùng kết luận và người chịu trách nhiệm, không đổi thành runtime PASS.

</details>

## Checklist nghiệm thu gói MAP-10

- [ ] Mỗi sơ đồ ghi loại góc nhìn, chú giải cạnh, ranh giới và trạng thái thiết kế/quan sát.
- [ ] N01–N11 có định danh ENV/SPACE/type/name và chủ trách nhiệm; không chỉ tên nghiệp vụ.
- [ ] O1–O3 trỏ nhất quán N08/N09/N10 trong danh mục, sơ đồ và phiếu đầu ra.
- [ ] Object nội bộ, shared reference và interface ngoài được phân biệt; không tự expose thêm nguồn.
- [ ] Grain/khóa của fact, dimension, text và output được viết đủ phạm vi; P99 không bị ép thành quan hệ bắt buộc.
- [ ] Measure có công thức, dấu, currency, cách aggregate và mẫu số 0; distinct có ngữ cảnh riêng.
- [ ] U_A/U_AB có tập khóa kỳ vọng độc lập, không dùng filter client thay bằng chứng quyền.
- [ ] Bridge U_A 6/5, U_AB 9/8 và các nhóm tiền khớp; dòng 0, P99 và số âm được giữ.
- [ ] Ca thiếu/trùng, fan-out, NULL và bù trừ bị phát hiện; không chỉ nhìn net hoặc số dòng visual.
- [ ] SOURCE_AS_OF, checkpoint/version và thời điểm quan sát có timezone; độ mới không suy từ deploy.
- [ ] Lineage bị giới hạn quyền/chế độ/mức mở rộng được ghi UNKNOWN cùng đầu mối xác nhận.
- [ ] Gói tách số fixture khỏi runtime; không chứa secret/dữ liệu ngoài audience và không tuyên bố đã deploy hoặc nghiệm thu SAP thật.

## Tổng kết

Sơ đồ mô hình chỉ có ích khi người nhận nối được **định danh → ngữ nghĩa → phạm vi → số kiểm soát → bằng chứng**. Trong MAP-10, ba đầu ra có ba mục đích khác nhau nhưng cùng hợp đồng chứng từ: O1 phân tích, O2 giải thích chi tiết, O3 kiểm soát nội bộ. Chúng không cần có cùng số dòng, nhưng phải giải thích được số liệu của cùng một lát dữ liệu được phép.

Điểm kết thúc đúng của bài là một gói mô tả có thể kiểm lại và sử dụng để chuẩn bị bước thực hành được ủy quyền. Chưa có tenant runtime thì không có kết luận “đã triển khai thành công”. Còn thiếu text hoặc bằng chứng identity thì phải giữ nguyên ngoại lệ, không bỏ dòng, mở quyền hoặc làm đẹp timestamp để hoàn tất tài liệu.

## Tài liệu tham khảo

Nguồn dưới đây là tài liệu SAP chính thức dùng để xác minh hành vi công cụ và phân loại object. MAP-10/V1, fixture, ID, chủ trách nhiệm, ngưỡng 30 phút, sơ đồ và các tiêu chí nghiệm thu là nội dung học tập tự xây dựng. Các trang SAP Learning được đọc trực tiếp; một số SAP Help tương tác không trả văn bản nên phần tương ứng được đối chiếu qua chỉ mục chính thức. Khi áp dụng cần chọn đúng loại space, phiên bản và đường tiêu thụ.

1. [SAP Learning — Working with Entity Relationship Models](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-entity-relationship-models_a670c923-7b34-4623-a2e2-215ba513bcbc): E/R model, entity và quy tắc mapping association theo semantic usage.
2. [SAP Learning — Outlining Objects in SAP Datasphere](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-objects-in-sap-datasphere_e433cdfd-d2c9-4b74-86ce-526090925d74): loại object, Data/Dependency Analysis và hướng lineage/impact.
3. [SAP Learning — Working with Analytic Models](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-analytic-models_c7cf24f2-5b59-4fe4-b992-08dc0376f294): fact source, dimension và measure trong analytic model.
4. [SAP Help — Impact and Lineage Analysis](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/9da4892cb0e4427ab80ad8d89e6676b8.html): object/cột, chế độ phân tích và giới hạn với object/space không được phép xem.
5. [SAP Help — Modeling Data in the Data Builder](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/5c1e3d4a49554fcd8fcf199d664d1109.html): semantic usage và vị trí của lớp tiêu thụ.
6. [SAP Help — Create a Fact to Contain Measurable Data](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/30089bd2aa754ab996a62cf5842ae60a.html): fact và phân biệt Expose for Consumption với nguồn cho analytic model.
7. [SAP Help — Consuming Data Exposed by SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/d7d56284bb5148c887ac4054689bfbca.html): đường tiêu thụ theo loại artifact, không coi mọi interface có cùng ngữ nghĩa.
8. [SAP Learning — Working with Data Access Controls](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-data-access-controls_d25acd35-1aa9-483d-b287-6b8918cbe9d3): ngữ cảnh bảo vệ mức dòng khi share/consume; bài chỉ mô phỏng kỳ vọng.
9. [SAP Help — Acquiring and Preparing Data in the Object Store](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/2a6bc3f6d79b4c39a01b6d58d043fbaf.html): giới hạn loại object trong file space, tránh áp sai phạm vi mô hình.
