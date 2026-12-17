# Theo dõi kế hoạch, thực tế, cam kết và chênh lệch theo đối tượng

Một đối tượng chi phí có actual thấp hơn plan chưa chắc đã tiết kiệm. Nó có thể còn nhiều PO chưa thực hiện, công việc đang chậm hoặc chi phí chưa được ghi nhận đúng kỳ. Ngược lại, tổng actual của dự án bằng plan có thể che một hạng mục vượt và một hạng mục chưa hoàn thành.

Theo dõi có ý nghĩa phải nối được bốn lớp: **mốc kế hoạch đã chọn, chi phí đã ghi nhận, nghĩa vụ còn mở và phần công việc còn phải làm**. Các lớp này cần được phân tích trên đúng cost center, order hoặc WBS, với cùng phạm vi thời gian, tiền tệ và cách ghi nhận. Từ đó, người làm SAP Functional mới xác định được sai lệch nằm ở nghiệp vụ, dữ liệu chủ, chứng từ hay định nghĩa báo cáo.

## 1. Mục tiêu và phạm vi áp dụng

Sau bài học, người học cần làm được:

- Lập một phạm vi so sánh rõ đối tượng, kỳ, phiên bản/category, currency và nguồn dữ liệu.
- Đọc plan, actual và open commitment mà không cộng trùng chuỗi PR–PO–nhận hàng/hóa đơn.
- Phân biệt chênh lệch lũy kế đến thời điểm báo cáo với dự báo chênh lệch khi kết thúc.
- Tránh cộng trùng real/statistical postings, cấp cha–con và luồng chi phí nội bộ.
- Đi từ tổng chênh lệch xuống chứng từ hoặc dòng kế hoạch để xác định nguyên nhân.
- Trình bày kết luận có số liệu, giới hạn và người chịu trách nhiệm xử lý.

Bài sử dụng mô hình quản trị trong SAP ERP và SAP S/4HANA. Công cụ, dữ liệu planning và commitment khác nhau theo edition, release và cấu hình. Ví dụ chính dùng project/WBS; ví dụ bổ sung dùng cost center. Internal order chỉ được xem xét ở môi trường có hỗ trợ. SAP S/4HANA Cloud Public Edition triển khai mới dùng project cho nhu cầu tương ứng; SAP nêu giới hạn internal order tại [KBA 2853554](https://userapps.support.sap.com/sap/support/knowledge/en/2853554).

Các số liệu và mã đối tượng trong bài là giả định để học. Đơn vị được ghi trong từng tình huống; không cộng các tình huống độc lập.

## 2. Bốn lớp số liệu cần tách trước khi so sánh

### 2.1. Các thuật ngữ làm việc

| Thuật ngữ | Câu hỏi được trả lời | Điểm cần giữ rõ |
|---|---|---|
| Plan — kế hoạch | Theo mốc được chọn, dự kiến công việc cần bao nhiêu chi phí? | Có phiên bản/category, kỳ và mức chi tiết |
| Actual — thực tế | Những chi phí nào đã được ghi nhận trong phạm vi chọn? | Không đồng nghĩa tiền đã trả |
| Open commitment — cam kết còn mở | Những nghĩa vụ có liên quan nào chưa được chuyển hết thành actual hoặc chưa được giải phóng? | Dùng số còn mở, không dùng nguyên giá mọi chứng từ lịch sử |
| Variance — chênh lệch | Hai đại lượng đã định nghĩa lệch nhau bao nhiêu? | Phải nêu công thức, dấu, mẫu số và thời gian |
| Budget — ngân sách kiểm soát | Hạn mức nào được cấp và được hệ thống kiểm theo thiết kế? | Không mặc nhiên bằng plan |
| Forecast — dự báo cập nhật | Với thông tin hiện có, dự kiến cuối công việc/năm sẽ ra sao? | Cần ngày chốt và giả định |
| ETC — ước tính phần còn lại | Từ sau ngày chốt còn cần bao nhiêu chi phí? | Nêu rõ đã gồm commitment hay chưa |
| EAC — ước tính tổng khi hoàn tất | Actual đến ngày chốt cộng phần chi phí dự kiến còn lại là bao nhiêu? | Không chỉ là một cách gọi khác của actual + commitment |

Một baseline có thể được phê duyệt làm mốc đánh giá nhưng không tự động trở thành hạn mức chặn giao dịch. Ngược lại, một khoản chi có thể còn nằm trong budget nhưng đã vượt baseline dùng để đánh giá hiệu quả.

Ví dụ độc lập: baseline toàn công việc 200, budget được cấp 220, EAC mới nhất 212. Ba kết luận cùng đúng: dự báo vượt baseline 12, chưa vượt budget theo so sánh tổng đơn giản, và cần giải thích vì sao dự báo tăng. Không đổi mốc so sánh sau khi thấy kết quả để làm mất dấu chênh lệch.

### 2.2. Actual không phải dòng tiền

Ví dụ dịch vụ được ghi nhận 8 triệu vào WBS, bỏ qua thuế:

~~~text
Ghi nhận chi phí:
  Nợ chi phí 8, gán WBS
  Có công nợ nhà cung cấp 8

Trả tiền sau đó:
  Nợ công nợ nhà cung cấp 8
  Có ngân hàng hoặc tài khoản thanh toán 8
~~~

Báo cáo chi phí theo WBS cần phản ánh bước ghi nhận chi phí. Việc invoice chưa được thanh toán không biến chi phí đã ghi nhận trở lại thành commitment. Tình trạng công nợ và thanh toán được kiểm riêng khi cần phân tích dòng tiền.

Với MM, actual có thể hình thành ở bước nhận hàng/dịch vụ hoặc hóa đơn tùy quy trình. Phải đọc luồng chứng từ và cấu hình thay vì mặc định “chỉ có invoice mới có actual”.

### 2.3. Actual + commitment là một góc nhìn, chưa chắc là forecast đầy đủ

Giả sử actual 80 và open commitment 50. Tổng 130 cho biết chi phí đã ghi nhận cộng nghĩa vụ còn mở trong phạm vi dữ liệu. Nếu còn một công việc dự kiến 20 chưa tạo PR/PO, dự báo tổng phải xét thêm 20.

Ngược lại, nếu ETC do chủ nhiệm lập là 70 và **đã gồm** commitment 50, thì:

~~~text
EAC = actual 80 + ETC 70 = 150
~~~

Không tính 80 + 50 + 70 = 200. Định nghĩa ETC phải được ghi ngay cạnh bảng để người đọc biết phần nào đã nằm trong số đó.

## 3. Chọn đối tượng và cách tổng hợp

### 3.1. Đối tượng trả lời những trách nhiệm khác nhau

| Đối tượng/chiều phân tích | Câu hỏi điển hình | Bằng chứng cần liên kết |
|---|---|---|
| Cost center | Đơn vị cung cấp hoặc sử dụng nguồn lực đã phát sinh gì? | Master, account, activity/allocations |
| Real internal order, nếu edition hỗ trợ | Một công việc riêng đã tập hợp bao nhiêu chi phí? | Source postings và settlement/reposting |
| WBS element | Hạng mục dự án nào phát sinh và còn nghĩa vụ gì? | Cấu trúc dự án, procurement, actual |
| Project | Toàn bộ phạm vi dự án đang đi theo mốc nào? | Tổng hợp WBS và phần trực tiếp ở cấp được phép |
| Profit center | Kết quả theo trách nhiệm lợi nhuận được phản ánh ra sao? | Chiều tổ chức và luồng FI/CO phù hợp |
| Statistical object | Cần thêm góc nhìn nào cho chi phí đã chịu thật ở nơi khác? | Dấu hiệu statistical và real cost object |

Không xem một danh sách gồm cost center, WBS và profit center là các “hộp chi phí độc lập” rồi cộng tất cả. Một phát sinh có thể xuất hiện ở nhiều chiều phân tích của cùng dòng dữ liệu.

### 3.2. Real và statistical phải được giữ trong báo cáo

Một hóa đơn 10 triệu có thể chịu chi phí thực tại cost center và đồng thời được ghi nhận thống kê để phân tích theo một đối tượng khác. Tổng chi phí thực vẫn là 10.

SAP lưu ý các analytical apps cho plan/actual có thể hiển thị cả real và statistical postings; trường xác định statistical giúp lọc và phân biệt. Xem [Analytical Apps for Plan/Actual Analysis](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/59d0135699bf8243e10000000a4450e5.html).

| Dòng phân tích minh họa | Giá trị | Tính chất | Được cộng vào tổng chi phí thực độc lập? |
|---|---:|---|---|
| CC-ADMIN | 10 | Real | Có, trong phạm vi tổng thực đang xét |
| Đối tượng đánh dấu sự kiện | 10 | Statistical | Không cộng thêm như một chi phí thực mới |

Khi xuất ra Excel, việc bỏ cột statistical có thể biến hai góc nhìn thành hai khoản chi. Luôn giữ khóa chứng từ hoặc dấu vết nguồn để giải thích quan hệ này.

Tương tự, nếu plan được tải vào một đối tượng real nhưng actual lại đang lọc góc statistical, chênh lệch không còn cùng phạm vi dù tên công việc nhìn giống nhau.

### 3.3. Cấp cha và cấp con không phải hai khoản riêng

Một dự án có WBS-A và WBS-B. Nếu dòng project đang là tổng hợp từ hai WBS:

~~~text
Project actual = WBS-A actual + WBS-B actual
~~~

Không cộng thêm dòng project vào hai dòng WBS. Muốn cộng các mức khác nhau, phải biết dòng nào là **giá trị trực tiếp**, dòng nào là **giá trị đã tổng hợp**.

Nếu cấp cha được phép có posting trực tiếp, tổng có thể là:

~~~text
Tổng dự án = giá trị trực tiếp cấp cha
           + các giá trị trực tiếp cấp con thuộc phạm vi
~~~

Đây là nguyên tắc tập hợp của bài; layout SAP cụ thể có thể hiển thị aggregated và non-aggregated theo cách riêng. Tài liệu [Monitor Projects via Project Budget Report](https://help.sap.com/docs/SAP_S4HANA_CLOUD_BEST_PRACTICES/458f105a03d7316db4aed71537b56a2f/eb300830f4c14979b8157d1424572d27.html?locale=en-US&state=PRODUCTION&version=2608) nêu việc hiển thị hai góc nhìn này.

### 3.4. Phân bổ nội bộ cần xem cả sender và receiver

Cost center cung cấp hoạt động có thể được credit, còn WBS sử dụng hoạt động được debit. Hai dòng thể hiện một luồng chuyển chi phí nội bộ. Khi tổng hợp cùng một miền sender–receiver, phải giữ dấu để tránh tạo thêm chi phí.

Ví dụ độc lập:

~~~text
Trước phân bổ:
  CC-SUPPORT chịu chi phí 100
  WBS-X chưa nhận phần hoạt động này

Phân bổ 30:
  CC-SUPPORT credit 30
  WBS-X debit 30

Sau phân bổ:
  CC-SUPPORT còn 70
  WBS-X nhận 30
  Tổng trong miền hai đối tượng = 100
~~~

Cộng chi phí trước phân bổ 100 với chi phí receiver sau phân bổ 30 sẽ cho 130 sai phạm vi thời điểm. Cộng giá trị gross của sender với debit receiver mà bỏ credit cũng có thể gây cùng lỗi.

## 4. Lập “hồ sơ phạm vi so sánh”

Trước khi xuất một bảng chênh lệch, ghi được các trường sau:

| Thành phần | Câu hỏi bắt buộc |
|---|---|
| Product/edition/release | Dữ liệu và app nào đang được dùng? |
| Company code/controlling area | Đang so cùng phạm vi tổ chức không? |
| Object và hierarchy | Đúng mã, đúng tập thành viên và đúng mức tổng hợp chưa? |
| Fiscal year/period | Kỳ hiện tại, YTD hay toàn vòng đời? |
| Ngày chốt dữ liệu | Actual và commitment lấy tại thời điểm nào? |
| Plan version/category | Baseline nào; có trộn forecast hoặc budget không? |
| Actual ledger/valuation | Đang xem cùng cơ sở đánh giá nào? |
| Commitment source/ledger | Cơ chế classic hay journal-based/predictive? |
| Currency type và currency | Transaction, company code, global/object; có cùng loại không? |
| Account/cost element scope | Có gồm secondary costs, credit và nhóm bị loại không? |
| Real/statistical | Tập giá trị nào được cộng? |
| Gross/net | Trước hay sau allocation/settlement? |
| Công thức measures | Dấu và mẫu số của chênh lệch là gì? |
| Authorization | Người chạy có thấy đủ đối tượng cần đối chiếu không? |

Nếu chưa trả lời được một trường có ảnh hưởng, kết luận phải nêu giới hạn đó. Ví dụ “actual thấp hơn plan trong bộ lọc đang chọn” chưa đủ thành kết luận “dự án tiết kiệm”.

### 4.1. Kỳ báo cáo: current period, YTD và lifetime

| Phạm vi | Sử dụng khi | Lỗi thường gặp |
|---|---|---|
| Một kỳ | Kiểm biến động và nghiệp vụ trong kỳ | So actual tháng này với plan lũy kế |
| YTD — từ đầu năm đến kỳ chốt | Đánh giá tiến độ chi phí trong năm | So actual sáu tháng với plan cả năm rồi gọi phần còn lại là tiết kiệm |
| Toàn vòng đời công việc | So tổng dự án/công việc qua nhiều năm | Chỉ lấy actual năm hiện tại, bỏ năm trước |
| Phần tương lai | Theo dõi nhu cầu còn lại và nghĩa vụ mở | Giả định mọi commitment đều thuộc cùng kỳ đã phát sinh actual |

Một commitment đang mở tại cuối tháng 6 có thể gắn ngày dự kiến chi phí ở tháng 8. Khi so plan/actual YTD đến tháng 6, không ép commitment tháng 8 thành actual YTD. Có thể trình bày nó ở cột riêng để đánh giá mức ràng buộc tương lai.

### 4.2. Tiền tệ và loại tiền

Cùng mã “VND” chưa đủ nếu một bảng dùng đơn vị đồng và bảng khác dùng triệu đồng. Với nhiều công ty/ngoại tệ, còn cần currency type và quy tắc quy đổi.

Plan thường dùng giả định tỷ giá lập kế hoạch; actual theo quy tắc ghi nhận thực tế; commitment có cơ sở quy đổi riêng. Muốn quy chênh lệch thành “do mua nhiều hơn”, trước hết phải kiểm yếu tố tỷ giá.

Trong bài số, toàn bộ giá trị được đặt cùng một currency và đơn vị để tách riêng logic quản trị. Khi triển khai thật, lưu cả số tiền gốc và số so sánh cần dùng, không cộng các transaction currency khác nhau.

## 5. Xác định plan đang ở đâu và mốc nào được phép so

### 5.1. Version và category không được ghép máy móc

Trong các mô hình ERP/CO truyền thống, người dùng thường gặp version. Trong planning của S/4HANA dựa trên ACDOCP, người dùng gặp plan category. Việc báo cáo đọc kho nào và cần chuyển dữ liệu giữa các mô hình phải được xác nhận; nhập plan ở một công cụ không bảo đảm mọi report đều đọc được ngay.

SAP mô tả sự khác biệt và các luồng chuyển trong [Planning on Cost Centers and Internal Orders](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/planning-on-cost-centers-and-internal-orders). Với Public Edition, kiến trúc financial planning dựa trên ACDOCP được nêu tại [Architecture Overview: Financial Planning](https://help.sap.com/docs/SAP_S4HANA_CLOUD/1cbcff7ccd35405ab445b223c1ab1588/f900a12c7abf4c91957478cd6f6e48e8.html?locale=en-us).

Bảng quản trị minh họa:

| Mốc nghiệp vụ | Nhãn minh họa | Quy tắc đọc |
|---|---|---|
| Baseline được duyệt | BASE-26 | Dùng làm mốc đánh giá; giữ lịch sử |
| Forecast chốt tháng 6 | FC-06 | Dùng dự báo mới, có giả định riêng |
| Budget kiểm soát | BUD-26 | Dùng theo cấu hình budget/AVC |
| Phương án chưa duyệt | SIM-02 | Không đưa vào mốc chính khi chưa được chọn |

Các nhãn trên không phải danh sách category có sẵn bắt buộc của SAP. Nhóm triển khai phải map chúng vào model/version/category thực tế được phép dùng.

### 5.2. Thiếu plan khác với plan bằng 0

Nếu actual 12 nhưng plan không hiển thị, có ít nhất ba khả năng:

1. Đã xác nhận không lập chi phí ở phạm vi đó: plan đúng là 0.
2. Có plan nhưng chọn sai category/kỳ/object/account.
3. Dữ liệu plan chưa được tải thành công hoặc chưa đến nguồn mà report đọc.

Ba trường hợp cần hành động khác nhau. Không tự điền 0 cho mọi ô rỗng rồi tính phần trăm.

Để kiểm tra, tìm một dòng plan đã biết: mã WBS/cost center, account, kỳ, category, currency và số tiền. Đối chiếu dòng đó ở nguồn planning rồi ở report đích. Có tổng cùng số nhưng khác account/kỳ chưa đủ chứng minh mapping đúng.

### 5.3. Kiểm import và job trước khi sửa báo cáo

Import có thể thay thế dữ liệu trong plan data scope, không chỉ bổ sung từng dòng nhìn thấy trong file. SAP mô tả cơ chế scope và ghi đè tại [Plan Data Scope](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/48f4b4785b8e45938ac44a67be8032d9/dd1d244504d44d928d3da20f710a7bd1.html).

Khi phát hiện baseline bất ngờ giảm sau một lần tải:

- Ghi lại category, năm, kỳ, đối tượng và các trường tạo scope.
- Kiểm dữ liệu nào được thay thế, có đối tượng ngoài dự định không.
- Kiểm số dòng và nội dung dữ liệu thực sự được ghi.
- Xem trạng thái job và log chi tiết, không chỉ thông báo đã gửi yêu cầu.

Chức năng [Financial Plan Data Logs](https://help.sap.com/docs/SAP_S4HANA_CLOUD/1cbcff7ccd35405ab445b223c1ab1588/3fd47526514145ffb940e57b7e16cb09.html) hỗ trợ xem severity, message và chi tiết log. Bài này chỉ yêu cầu kiểm chứng plan đã có; khi cần tải/sửa, phải dùng đúng scope đã xác định và quy trình của hệ thống.

## 6. Xác định actual: nguồn, dấu và mức hoàn tất kỳ

### 6.1. Actual có nhiều nguồn

| Nhóm actual | Chứng từ/chiều cần truy vết | Câu hỏi kiểm tra |
|---|---|---|
| Dịch vụ, chi phí ngoài | FI/MM invoice, PO/item, receiving/service evidence | Có đúng object và đúng kỳ không? |
| Vật tư tiêu dùng | Material document, vật tư, movement, account assignment | Là xuất dùng hay chỉ mua vào tồn kho? |
| Hoạt động nội bộ | Sender, receiver, activity type, lượng và giá | Có bị bỏ khỏi bộ lọc secondary costs không? |
| Allocation/reposting | Cycle/document, sender/receiver, kỳ | Chi phí đang ở đâu sau xử lý? |
| Settlement | Sender, receiver, rule và lần chạy | Đang xem chi phí nguồn hay balance sau chuyển? |
| Credit memo/reversal | Chứng từ gốc và chứng từ điều chỉnh | Đã giữ dấu và loại trừ trùng đúng chưa? |
| Revaluation cuối kỳ | Giá/đánh giá mới, chứng từ delta | Báo cáo trước và sau chốt có cùng mức hoàn tất không? |

Không coi mọi debit của một đối tượng là mua ngoài. Không bỏ secondary cost chỉ vì báo cáo chi phí FI theo tài khoản gốc không có cùng trình bày.

Trong S/4HANA, FI và CO actual gắn với Universal Journal; việc tích hợp không loại bỏ nhu cầu so cùng ledger, currency, account và phạm vi đối tượng. SAP mô tả nền tảng tại [Discussing the Universal Journal](https://learning.sap.com/courses/outlining-cost-management-and-profitability-analysis/discussing-the-concept-of-the-universal-journal_f62cf151-5562-44f5-8ff6-df16fb232e94).

### 6.2. Báo cáo trước và sau cuối kỳ có thể khác hợp lệ

Giả sử báo cáo ngày 30 có actual 100. Ngày 2 tháng sau, kế toán ghi nhận điều chỉnh vào kỳ trước thêm 6 và phân bổ nội bộ thêm 4. Báo cáo cùng kỳ sau cập nhật thành 110.

Chênh 10 không tự chứng minh report sai. Cần có cầu nối:

~~~text
Actual đã trích lần trước              100
Điều chỉnh ghi vào cùng kỳ              +6
Phân bổ nội bộ ghi vào cùng kỳ          +4
Actual sau hoàn tất xử lý              110
~~~

Một bảng gửi quản lý nên ghi “trước allocation”, “sau closing” hoặc ngày chốt cụ thể. Nếu không cố định thời điểm, hai người có thể cùng chọn kỳ 6 nhưng vẫn lấy hai bộ số khác nhau.

## 7. Đọc commitment theo phần nghĩa vụ còn lại

### 7.1. Dòng đời PR–PO–actual

Trong luồng CO/MM phù hợp, PR tạo PR commitment; PO tham chiếu PR giảm phần PR tương ứng và tạo PO commitment; nhận hàng/dịch vụ hoặc invoice tiếp tục giảm commitment theo logic nghiệp vụ. Cần kích hoạt commitment management và đáp ứng điều kiện cập nhật. SAP mô tả tại [Commitments Management Flow](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/097cd0531d8b4208e10000000a174cb4.html?locale=en-US).

Ví dụ độc lập, đơn vị triệu VND. PR 120 được chuyển một phần thành PO 100; PR còn 20 chưa chuyển. Giả định goods receipt có định giá tạo actual và giảm PO commitment; invoice cùng giá không tạo chi phí lần hai.

| Thời điểm | Actual lũy kế | PR commitment còn mở | PO commitment còn mở | Tổng actual + open commitments |
|---|---:|---:|---:|---:|
| Tạo PR 120 | 0 | 120 | 0 | 120 |
| Tạo PO 100 tham chiếu PR | 0 | 20 | 100 | 120 |
| Nhận phần hàng/dịch vụ 40 | 40 | 20 | 60 | 120 |
| Invoice 40 cùng giá cho phần đã nhận | 40 | 20 | 60 | 120 |
| Hủy nhu cầu PR còn 20 có căn cứ | 40 | 0 | 60 | 100 |
| Hoàn thành phần PO còn 60 | 100 | 0 | 0 | 100 |

Bảng minh họa trạng thái còn mở tại mỗi thời điểm. Không cộng các dòng thời điểm để thành “tổng cam kết”. Cũng không tính 120 PR gốc + 100 PO gốc + 40 actual vì ba số đó chứa các phần nhu cầu đã chuyển tiếp.

Với luồng non-valuated GR hoặc không có GR, invoice có thể là bước giảm commitment và ghi actual. Với dịch vụ, cần đọc chứng từ dịch vụ và PO history. SAP trình bày các nhánh này tại [Commitment costs in cost center accounting](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361880880.html).

### 7.2. Classic và journal-based commitment cần được phân biệt

Một số hệ thống dùng classic commitment management; một số chức năng S/4HANA dùng posting trong extension/prediction ledger để biểu diễn commitment. Không gộp hai nguồn như hai loại nghĩa vụ độc lập của cùng PO.

Tài liệu [Configuring the New Commitment Management Solution](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/configuring-the-new-commitment-management-solution) nêu các mô hình và giới hạn; report mới và report cũ có thể không đọc cùng nguồn. Vì vậy:

- Ghi tên nguồn/report dùng để lấy commitment.
- Xác nhận loại đối tượng được cơ chế đó hỗ trợ.
- Xác nhận actual được lấy từ cơ sở nào và commitment measure lấy từ đâu.
- Không cộng toàn bộ journal entries của underlying ledger và extension ledger để tự tạo chỉ tiêu commitment.
- Không mặc định mọi cơ chế cùng hỗ trợ manual funds commitments hoặc cùng quy trình chuyển năm.

Trong Public Edition, Predictive Commitments Management có phạm vi và điều kiện kích hoạt riêng; không chỉ là một cột có thể bật trong mọi report. Xem [Describing Budget Availability Control & Commitment Management on Cost Centers](https://learning.sap.com/courses/applying-business-processes-in-management-accounting-and-profitability-analysis/controlling-budgets-and-managing-commitments-on-cost-centers_b67eaf2e-8157-4886-a27b-23544f5adfbb).

### 7.3. Kiểm commitment bằng khóa chứng từ

Tối thiểu cần giữ:

| Khóa/dữ liệu | Mục đích |
|---|---|
| PR/PO number và item | Biết nghĩa vụ bắt nguồn từ đâu |
| Account assignment line | Biết phần giá trị thuộc object nào |
| Object | Nối đúng WBS/cost center/order phù hợp |
| Commitment category/value type hoặc measure tương ứng | Phân biệt PR, PO và nguồn khác |
| Currency, đơn vị, số lượng nếu cần | Kiểm cùng cơ sở định giá |
| Expected date/fiscal period | Biết nghĩa vụ thuộc thời gian nào |
| Open amount và source history | Giải thích phần đã giảm, phần còn lại |
| Completion/deletion/cancellation evidence | Chứng minh giải phóng nghĩa vụ có căn cứ |

Với multiple account assignment, một PO không nhất thiết thuộc toàn bộ giá trị vào từng object. Ví dụ PO 50 chia A 60%, B 40% tạo phần dự kiến 30 và 20 theo giả định phân bổ. Không lấy 50 cho A và thêm 50 cho B.

App [Manage Purchase Requisitions – Professional](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/4d029b57aba49f2de10000000a44147b.html) mô tả commitment theo item/account-assignment line và giá trị còn lại sau giảm. Điều này giúp xác định mức chi tiết cần giữ khi drill down.

### 7.4. Không còn commitment chưa chắc đã xong công việc

Commitment 0 có thể do đã thực hiện hết, đã hủy hợp lệ hoặc dữ liệu chưa được cập nhật/không thuộc nguồn đang xem. Cần bằng chứng PO history và xác nhận nhu cầu.

Ngược lại, còn commitment lâu ngày không tự chứng minh còn phải mua thật. Có thể có PO dư sau khi công việc kết thúc. Người mua và chủ nhiệm cần xác nhận phần nào phải thực hiện, phần nào phải đóng/hủy theo quy trình.

Không đánh dấu completion chỉ để làm giảm cột commitment. Việc xử lý trạng thái chứng từ phải phản ánh nghĩa vụ và khối lượng thực tế.

## 8. Định nghĩa chênh lệch trước khi tô màu kết quả

### 8.1. Các công thức dùng trong bài

Quy ước của bài: chi phí debit dương; credit giảm chi phí âm; đối với một phạm vi chi phí tương đương, chênh lệch actual − plan dương nghĩa là actual cao hơn plan.

~~~text
Δ YTD = actual YTD - plan YTD

Tỷ lệ Δ theo plan = (actual YTD - plan YTD) / plan YTD × 100
  Chỉ dùng khi plan YTD > 0 và có ý nghĩa so sánh

Mức đã phát sinh và ràng buộc
  = actual đến ngày chốt + open commitment tại ngày chốt

EAC = actual đến ngày chốt + ETC

Nếu ETC được tách thành hai phần không trùng:
  EAC = actual + open commitment dự kiến thực hiện
               + ước tính công việc chưa nằm trong commitment

Chênh lệch dự báo cuối công việc
  = EAC - baseline toàn công việc
~~~

Công thức EAC tách commitment chỉ dùng khi phần commitment được đánh giá sẽ thực hiện với giá trị đang dùng và phần ước tính thêm không trùng. Khi có dự kiến hủy PO, thay đổi giá hoặc thiếu dữ liệu, phải ghi các điều chỉnh dự báo riêng.

### 8.2. Phần trăm trong app có thể dùng mẫu số khác

Không mặc định mọi cột “variance %” đều là Δ/plan. Một tài liệu query Cost Centers – Plan/Actuals mô tả absolute deviation là actual − plan nhưng percentage deviation có logic chia theo actual, kèm xử lý dấu/zero. Xem [Cost Centers – Plan/Actuals, C_COSTCENTERPLANACTQ2001](https://help.sap.com/docs/PRODUCT_ID/6b356c79dea443c4bbeeaf0865e04207/40aaf2cb1d104c608011d037fc72dac5.html).

Ví dụ actual 90, plan 100:

~~~text
Absolute deviation          = 90 - 100 = -10
Công thức của bài, theo plan = -10 / 100 = -10%
Nếu measure chia theo actual = -10 / 90 ≈ -11,11%
~~~

Hai tỷ lệ không phải tự động là lỗi dữ liệu. Cần đọc định nghĩa measure của app/query/release đang dùng. Trong bản trích xuất tự lập, đặt tên “Δ/plan (%)” thay vì chỉ “%”.

Với plan 0 và actual 8, hiển thị “ngoài kế hoạch; chênh +8”, còn tỷ lệ Δ/plan là không xác định. Không hiển thị 800% hoặc 100% bằng một mẫu số tự đặt. Với plan âm hoặc số net gần 0, phần trăm cũng có thể gây hiểu nhầm; nên dùng số tuyệt đối và giải thích cấu phần.

### 8.3. Dấu và ý nghĩa kinh doanh

| Tình huống | Chênh lệch số học | Kết luận cần thêm |
|---|---|---|
| Chi phí mua cùng khối lượng tăng | Actual cao hơn plan | Có thể là giá, mix hoặc phạm vi; cần chứng từ |
| Chi phí thấp vì công việc chưa làm | Actual thấp hơn plan | Chưa được gọi là tiết kiệm |
| Credit nội bộ ít hơn plan | Net cost có thể tăng | Kiểm output và phân bổ, không chỉ primary cost |
| Có credit memo | Actual ròng giảm | Kiểm điều chỉnh đúng công việc/kỳ |
| Có settlement ra receiver | Balance sender giảm | Chi phí nguồn của công việc có thể không giảm |
| Cùng tổng nhưng cơ cấu đổi | Chênh tổng bằng 0 | Kiểm nhóm vượt được bù bởi nhóm thiếu |

Màu đỏ/xanh chỉ hữu ích sau khi quy định rõ ý nghĩa. Đối với doanh thu, credit, cost recovery hoặc đối tượng sau allocation, logic “dương là xấu” không thể áp dụng mọi dòng.

### 8.4. Phân tích giá và lượng là bước sâu hơn

Ví dụ độc lập, cùng một loại nguồn lực, bỏ qua thay đổi mix:

~~~text
Plan:   100 đơn vị × 2,00 = 200
Actual: 110 đơn vị × 2,20 = 242
Chênh tổng = 42

Ảnh hưởng giá = (2,20 - 2,00) × 110 = 22
Ảnh hưởng lượng = (110 - 100) × 2,00 = 20
22 + 20 = 42
~~~

Đây là phép tách quản trị theo quy ước đã nêu, không phải khẳng định mọi app SAP sẽ hiển thị đúng hai variance categories này. Phân tích variance/target cost trong CO còn phụ thuộc hoạt động thực tế, fixed/variable cost và cấu hình. Xem [Outlining Variance Analysis and Actual Price Calculation](https://learning.sap.com/courses/applying-business-processes-in-management-accounting-and-profitability-analysis/outlining-variance-analysis-and-actual-price-calculation_ac450821-c617-4c71-ac92-3c32a7158ca8).

Muốn đánh giá hiệu suất cost center, có thể cần so actual với target cost ở mức hoạt động thực tế thay vì chỉ so static plan. Không coi tăng chi phí theo tăng sản lượng hợp lệ là bằng chứng lãng phí nếu chưa chuẩn hóa khối lượng.

## 9. Ca chính: hai WBS có tổng actual bằng plan nhưng forecast vượt

### 9.1. Dữ kiện và giới hạn

Dự án P-LEARN-26 triển khai hai hạng mục nền tảng đào tạo:

- WBS-A: Xây dựng nội dung và công cụ.
- WBS-B: Tích hợp và triển khai.

Chốt số tại cuối kỳ 6/2026. Năm tài chính trùng năm dương lịch trong giả định. Công việc chỉ diễn ra trong năm 2026; không có actual năm trước.

Phạm vi:

- Company code VN10, controlling area A100.
- Tất cả giá trị là **triệu VND**, cùng currency và cơ sở đánh giá.
- Baseline và plan YTD thuộc cùng mốc được duyệt.
- Actual được chốt sau các bút toán thuộc dữ kiện; là real costs, trước settlement đưa ra ngoài dự án.
- Commitment lấy tại cùng ngày chốt; chỉ gồm các phần PO còn mở đã xác nhận.
- Không có PR mở ngoài PO, không có funds commitment, project stock, thuế, ngoại tệ, doanh thu hoặc vốn hóa.
- Không có direct postings tại cấp project cha; dòng project là tổng hai WBS.
- Hai WBS không có luồng chuyển chi phí qua lại.
- ETC bổ sung do chủ nhiệm lập **chưa gồm** các commitment đang liệt kê.
- Giả định commitment sẽ được thực hiện đúng giá trị còn mở, không có hủy hay điều chỉnh giá dự báo.

### 9.2. Mốc kế hoạch và budget

| Đối tượng | Baseline toàn công việc | Plan YTD kỳ 1–6 | Plan phần sau kỳ 6 | Budget hiện hành |
|---|---:|---:|---:|---:|
| WBS-A | 240 | 150 | 90 | 250 |
| WBS-B | 160 | 100 | 60 | 170 |
| **Project tổng hợp** | **400** | **250** | **150** | **420** |

Budget trong ca được phân bổ theo các WBS như bảng. Để minh họa số học, giả định giá trị được kiểm soát chỉ gồm actual và commitment liệt kê, không có ngoại lệ/giá trị khác. Cách tính available budget thật phải theo mô hình budget, cấp kiểm soát và cấu hình dự án.

### 9.3. Nguồn actual của từng WBS

Các nhãn là khóa học tập, không phải số chứng từ thật.

| Nhãn | Nguồn | WBS-A | WBS-B | Dấu vết cần có |
|---|---|---:|---:|---|
| SV-PO | Phần dịch vụ của PO đã thực hiện và ghi nhận | 60 | 20 | PO/item, nhận dịch vụ/ghi sổ |
| SV-OTHER | Dịch vụ khác đã ghi nhận, không còn commitment tương ứng trong ca | 20 | 50 | Chứng từ nguồn và account assignment |
| MAT | Vật tư tiêu dùng | 18 | 30 | Chứng từ xuất |
| ACT | Hoạt động hỗ trợ nội bộ | 40 | 12 | Sender, activity type, lượng và giá |
| **Actual YTD** | | **138** | **112** | **Tổng 250** |

Trong SV-PO, nếu có cả chứng từ nhận dịch vụ và invoice, giá trị bảng vẫn chỉ đếm chi phí một lần. ACT là chi phí nhận từ nguồn nội bộ; không phải khoản trả tiền ngoài mới.

Plan YTD chi tiết:

| Nhóm nguồn | Plan A | Actual A | Δ A | Plan B | Actual B | Δ B |
|---|---:|---:|---:|---:|---:|---:|
| Dịch vụ ngoài | 90 | 80 | −10 | 60 | 70 | +10 |
| Vật tư | 20 | 18 | −2 | 25 | 30 | +5 |
| Hoạt động nội bộ | 40 | 40 | 0 | 15 | 12 | −3 |
| **Tổng** | **150** | **138** | **−12** | **100** | **112** | **+12** |

A thấp hơn plan 12; B cao hơn plan 12. Chưa có dữ liệu tiến độ vật lý hoặc giải thích đơn giá/khối lượng nên chưa được kết luận A hiệu quả hơn hoặc B lãng phí.

### 9.4. Commitment còn mở

| PO | Đối tượng | Giá trị PO thuộc đối tượng trong ca | Phần đã thực hiện và ghi actual | Commitment còn mở |
|---|---|---:|---:|---:|
| PO-A | WBS-A | 130 | 60 | 70 |
| PO-B | WBS-B | 50 | 20 | 30 |
| **Tổng** | | **180** | **80** | **100** |

Hai khoản actual 60 và 20 đã nằm trong SV-PO của bảng nguồn. Không cộng 180 PO gốc vào actual 250.

~~~text
WBS-A: actual 138 + open commitment 70 = 208
WBS-B: actual 112 + open commitment 30 = 142
Project: actual 250 + open commitment 100 = 350
~~~

Khoản 350 là actual đến ngày chốt cộng nghĩa vụ mở của tương lai. Nó không được gọi là actual YTD 350.

### 9.5. Chênh lệch YTD nhìn theo từng đối tượng

| Đối tượng | Plan YTD | Actual YTD | Δ actual − plan | Δ/plan theo quy ước bài |
|---|---:|---:|---:|---:|
| WBS-A | 150 | 138 | −12 | −8% |
| WBS-B | 100 | 112 | +12 | +12% |
| **Project** | **250** | **250** | **0** | **0%** |

Cách đọc đúng: tổng actual YTD bằng tổng plan YTD; các hạng mục có biến động ngược chiều. Cách đọc chưa có bằng chứng: “dự án chắc chắn hoàn tất đúng tổng chi phí 400”.

Tỷ lệ project phải tính từ tổng có cùng phạm vi: (250 − 250)/250 = 0%. Không lấy trung bình đơn giản của −8% và +12% để ra +2%.

### 9.6. Thêm phần việc chưa nằm trong commitment

Chủ nhiệm xác nhận ước tính chi phí còn lại ngoài các PO mở:

| Đối tượng | Open commitment dự kiến thực hiện | Ước tính thêm chưa nằm trong commitment | ETC tổng từ sau ngày chốt |
|---|---:|---:|---:|
| WBS-A | 70 | 32 | 102 |
| WBS-B | 30 | 33 | 63 |
| **Project** | **100** | **65** | **165** |

32 và 33 có thể gồm phần công việc, nguồn lực hoặc nhu cầu chưa tạo nghĩa vụ mua; chúng là dữ kiện dự báo của ca. Không tự coi hai số này đã là commitment trong SAP.

~~~text
EAC A = actual 138 + commitment 70 + ETC ngoài commitment 32 = 240
EAC B = actual 112 + commitment 30 + ETC ngoài commitment 33 = 175
EAC project = 250 + 100 + 65 = 415
~~~

So với baseline:

| Đối tượng | Baseline toàn công việc | EAC | EAC − baseline |
|---|---:|---:|---:|
| WBS-A | 240 | 240 | 0 |
| WBS-B | 160 | 175 | +15 |
| **Project** | **400** | **415** | **+15** |

Dự báo project vượt baseline 15, tương đương 3,75% theo mẫu số baseline 400. WBS-B cần hồ sơ giải thích và hành động quản trị. Đến thời điểm này, vẫn phải xác minh nguyên nhân tăng 15; các bảng chưa chỉ ra đó là thay đổi phạm vi, giá hay năng suất.

### 9.7. Cầu nối từ chênh lệch YTD đến chênh lệch cuối công việc

~~~text
WBS-A:
  Actual YTD - plan YTD           = 138 - 150 = -12
  ETC - plan phần tương lai       = 102 - 90  = +12
  EAC - baseline                  = -12 + 12 = 0

WBS-B:
  Actual YTD - plan YTD           = 112 - 100 = +12
  ETC - plan phần tương lai       = 63 - 60   = +3
  EAC - baseline                  = 12 + 3 = +15

Project:
  Chênh YTD                       = 0
  ETC - plan phần tương lai       = 165 - 150 = +15
  Chênh dự báo cuối               = +15
~~~

A có actual YTD thấp nhưng còn nhu cầu tương lai cao hơn phần plan tương lai. Đây là dấu hiệu cần kiểm tiến độ và thời điểm thực hiện; chưa phải bằng chứng tiết kiệm 12. B vừa có actual cao hơn mốc YTD vừa có ETC cao hơn phần tương lai của baseline.

### 9.8. Budget cho ra một câu trả lời khác

Theo giả định đơn giản của ca:

| Đối tượng | Budget | Actual + commitment | Khoảng còn lại theo dữ liệu kiểm soát giả định | Budget − EAC |
|---|---:|---:|---:|---:|
| WBS-A | 250 | 208 | 42 | 10 |
| WBS-B | 170 | 142 | 28 | −5 |
| **Project** | **420** | **350** | **70** | **5** |

Cột 70 là khoảng còn lại sau actual và commitment theo giả định; cột 5 là phần chênh giữa budget tổng và EAC. Không đổi tên cột 5 thành available budget của SAP nếu 65 chi phí dự báo chưa được đưa vào assigned value.

WBS-B có EAC 175 cao hơn budget tại WBS 170 dù project còn 5 trên tổng. Không tự kết luận phần dư của A có thể bù B: khả năng chuyển ngân sách và cấp kiểm soát phụ thuộc thiết kế, phê duyệt và cấu hình.

Cũng không kết luận hệ thống chắc chắn phải báo lỗi ở ngày chốt: assigned value giả định của B mới là 142. Dự báo ngoài commitment không tự trở thành một giao dịch đang được AVC kiểm.

### 9.9. Ba phép cộng sai có thể phát hiện ngay

| Cách tính sai | Kết quả sai | Vì sao sai? |
|---|---:|---|
| Actual project 250 + nguyên giá PO 180 | 430 | Đếm lại phần PO đã thực hiện 80 |
| Actual project 250 + actual A 138 + actual B 112 | 500 | Cộng cấp tổng với các cấp con |
| Actual 250 + commitment 100 + ETC tổng 165 | 515 | ETC tổng đã chứa commitment 100 |

Ba số đúng cần nhớ trong ca là:

~~~text
Actual YTD project              250
Actual + open commitment        350
EAC với phần việc còn lại đủ    415
~~~

Mỗi số trả lời một câu hỏi riêng. Không chọn một số để thay cho cả ba.

## 10. Ví dụ bổ sung: cost center có net actual tăng dù primary cost giảm

Ví dụ này độc lập với dự án P-LEARN-26. Không cộng vào số liệu ca chính.

Cost center CC-SUPPORT cung cấp hoạt động cho các bộ phận sử dụng. Đơn vị triệu VND; cùng kỳ và cùng currency. Mức giá phân bổ giả định giữ ở 0,50 triệu/đơn vị hoạt động để tách ảnh hưởng lượng output.

| Thành phần | Plan YTD | Actual YTD | Actual − plan |
|---|---:|---:|---:|
| Chi phí nguồn debit | 175 | 170 | −5 |
| Credit phân bổ hoạt động | −70 | −52 | +18 |
| **Net cost còn tại cost center** | **105** | **118** | **+13** |

Số lượng hoạt động:

~~~text
Plan output   = 140 × 0,50 = credit 70
Actual output = 104 × 0,50 = credit 52

Net plan      = 175 - 70 = 105
Net actual    = 170 - 52 = 118
Chênh net     = 118 - 105 = +13
Cầu nối       = primary/source cost giảm 5 + credit giảm 18 = net tăng 13
~~~

Nếu chỉ nhìn nguồn debit giảm 5, người đọc có thể kết luận cost center tiết kiệm. Nếu chỉ nhìn net tăng 13, người đọc có thể cho rằng chi phí mua ngoài tăng 13. Cả hai đều thiếu cấu phần còn lại.

Để giải thích, cần kiểm output thực tế, activity confirmations, receiver và kỳ ghi phân bổ. Không tự quy toàn bộ credit giảm là lỗi: có thể output thật giảm, công việc chưa xác nhận hoặc phân bổ chưa hoàn tất.

Không kết luận cost center phải luôn về 0. Với mục tiêu phân tích hiệu suất, cần thiết kế target cost/actual rate và fixed-variable cost phù hợp. Bảng trên chỉ chứng minh phép đối chiếu gross/credit/net của một kỳ.

## 11. Chọn báo cáo theo câu hỏi, xác nhận định nghĩa measure

### 11.1. Bộ công cụ có thể gặp

| Câu hỏi | Công cụ SAP có thể phù hợp | Cần xác nhận |
|---|---|---|
| Plan và actual lệch ở object/account nào? | Cost Centers/Projects – Plan/Actuals hoặc report tương đương | Category, kỳ, currency, real/statistical |
| Chi phí thực gồm những dòng nào? | Actuals app, Display Line Items – Cost Accounting | Account, object, ledger và dấu |
| Nghĩa vụ mở đến từ PR/PO nào? | Commitments by Cost Center hoặc project procurement/report | Cơ chế commitment và khóa item |
| Budget còn lại theo kiểm soát là bao nhiêu? | Cost Center Budget Report, Project Budget Report | Account group, budget carrier, assigned-value logic |
| Dự án có cấu phần plan/actual/commitment nào? | Project Cost Report – Plan/Actual | Hierarchy, stock, source category, định nghĩa variance |
| Baseline đã tải có đúng không? | Display Financial Plan Data, logs/jobs của planning | Scope, category và dữ liệu đã ghi |
| Luồng phân bổ đi đâu? | Allocation/settlement documents và line items | Sender, receiver và lần chạy |

Các analytical apps có thể hỗ trợ drill-down đến chiều chi tiết; availability và nội dung thay đổi theo product/release. Không dùng việc một tile không có trên launchpad làm bằng chứng ngay rằng dữ liệu không tồn tại.

### 11.2. Account group có thể làm báo cáo budget khác báo cáo actual

Cost Center Budget Report chỉ phân tích tài khoản theo phạm vi account groups của budget availability control profile. Nếu tài khoản không nằm trong nhóm được gán, dữ liệu có thể không hiện trong report này. SAP nêu điều kiện tại [Cost Center Budget Report](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/47ef8703e5ab4a83b9b833315f745290.html).

Vì vậy, actual toàn bộ cost center 100 và actual trong report budget 85 có thể do report budget chỉ bao phủ một tập account. Muốn gọi 15 là “thiếu dữ liệu”, phải xác nhận tài khoản của 15 có thuộc phạm vi được thiết kế hay không.

Hồ sơ đối chiếu cần có cầu nối:

~~~text
Actual toàn phạm vi cost center       100
Account ngoài nhóm budget đang xem    -15
Actual thuộc nhóm budget               85
~~~

Đây là ví dụ phạm vi, không phải khuyến nghị loại chi phí khỏi kiểm soát. Nếu thiết kế yêu cầu kiểm cả 100, cần điều tra và xử lý cấu hình/phạm vi theo quy trình.

### 11.3. Overall variance của project không phải mọi chênh lệch trong bài

SAP mô tả một enhancement của Project Cost Report từ Public Edition 2602, trong đó overall variance là planned cost trừ tổng actual, commitment và project stock cost. Xem [Overall Variance in Project Cost Report](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/a75fe8e5c86d4faabe7b3e3e08589a21.html?locale=en-US&state=PRODUCTION&version=2602.00).

Trong ca chính không có project stock, nếu measure lấy baseline toàn công việc 400:

~~~text
Plan - actual - commitment = 400 - 250 - 100 = 50
~~~

50 không phải dự báo tiết kiệm cuối dự án, vì chưa đưa 65 công việc ngoài commitment vào. Công thức quản trị EAC − baseline của bài là 415 − 400 = +15. Hai chỉ tiêu dùng thành phần và hướng dấu khác nhau.

Nếu hệ thống có project stock, không được lấy công thức không có stock của ca để ép khớp report. Trước khi đối chiếu, ghi rõ measure nào có thành phần đó và phạm vi nghiệp vụ của dự án.

### 11.4. Plan tải thành công chưa chắc mọi report dùng cùng một mốc

Một nhóm có thể chọn plan category BASE-26 trong project report, nhóm khác chọn forecast FC-06 trong một report tổng hợp. Tổng plan khác nhau là điều có thể giải thích bằng category.

Ngoài category, kiểm hierarchy version/key date nếu công cụ có áp dụng, object assignments và account hierarchy. Đối tượng đã được chuyển tổ chức có thể xuất hiện ở nhóm khác khi dùng thời điểm cấu trúc khác.

Khi báo cáo có ledger/parallel valuation, phải chọn đúng cơ sở so sánh. SAP có mô tả các app và yêu cầu theo ledger trong [Universal Parallel Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/e55549ee96814207af9232a7688dd64a/9dcffed7a95741f9abe0db8bfd8a7f81.html?locale=en-US&state=PRODUCTION&version=2025.1_UPA). Không suy rằng số của một ledger đại diện cho mọi valuation.

## 12. Quy trình đối chiếu từ tổng đến chứng từ

### 12.1. Bước 1 — Chốt câu hỏi

Thay câu “kiểm tra báo cáo chi phí” bằng câu cụ thể:

> Đến cuối kỳ 6/2026, actual real costs của hai WBS so với plan YTD của baseline đã duyệt lệch bao nhiêu; nghĩa vụ mở và phần việc ngoài commitment làm EAC thay đổi thế nào?

Câu hỏi này xác định ba bảng cần có: plan/actual YTD, commitment tại ngày chốt và forecast phần còn lại. Không bắt một bảng trả lời cả ba nếu nó không chứa đủ dữ liệu.

### 12.2. Bước 2 — Cố định bộ lọc và nguồn

Ghi lại hồ sơ phạm vi ở mục 4. Lưu tên report/variant, thời điểm lấy dữ liệu và category.

Đối với ca chính, tối thiểu phải thống nhất:

~~~text
VN10 / A100
P-LEARN-26, chỉ WBS-A và WBS-B
Fiscal year 2026; actual và plan YTD kỳ 1–6
Baseline toàn công việc và phần tương lai thuộc cùng mốc
Triệu VND; cùng currency type và cơ sở đánh giá
Actual real costs, trước settlement ra ngoài dự án
Open commitment tại cuối kỳ 6
ETC ngoài commitment do chủ nhiệm xác nhận
~~~

Nếu người đối chiếu không có quyền xem WBS-B, tổng project quan sát được có thể thiếu phạm vi cần kiểm. Cần xác định điều kiện quyền theo thông báo và chức năng, không dùng một bản trích hạn chế để khẳng định toàn dự án chỉ có WBS-A.

### 12.3. Bước 3 — Kiểm plan trước khi giải thích variance

Kiểm tổng baseline 400, plan YTD 250 và từng dòng A/B. Sau đó drill xuống account/nhóm nguồn, xác nhận không chọn nhầm budget 420 làm baseline.

Một lỗi cần phát hiện sớm là baseline toàn công việc đúng 400 nhưng plan YTD sai phân kỳ. Nếu một phần plan tháng 7 được tải nhầm tháng 6, tổng năm vẫn đúng nhưng Δ YTD sai.

Không sửa actual để khớp plan phân kỳ sai. Xác định dữ liệu nào sai, ai xác nhận và cách hiệu chỉnh có lịch sử.

### 12.4. Bước 4 — Kiểm actual và dấu vết nguồn

Từ tổng actual 250, đi xuống:

~~~text
WBS-A 138:
  dịch vụ 80, vật tư 18, hoạt động 40

WBS-B 112:
  dịch vụ 70, vật tư 30, hoạt động 12
~~~

Chọn mẫu các dòng có chênh lệch đáng kể và nối đến chứng từ nguồn. Kiểm dấu, reversal, object, kỳ và account assignment. Với phần nguồn nội bộ, kiểm cả sender và receiver.

Nếu thấy dòng 40 hoạt động xuất hiện ở WBS-A và một dòng credit −40 trên cost center cung cấp, đó là dấu vết cần nối, không phải hai giá trị dương để cộng thành 80.

### 12.5. Bước 5 — Kiểm commitment theo item

Từ commitment 100, đi xuống PO-A còn 70 và PO-B còn 30. Kiểm PR đã giảm phần chuyển thành PO và không còn PR mở ngoài dữ kiện.

Nếu hệ thống thực hành ra 120, cần tìm item còn 20 thêm. Nó có thể là nhu cầu thật, PR dư hoặc do khác nguồn/thời điểm. Không tự trừ 20 chỉ vì đáp án của ca là 100.

Với dữ liệu thật khác đề, ghi rõ khác biệt và tái lập kết quả theo dữ kiện đã xác minh.

### 12.6. Bước 6 — Kiểm forecast không cộng trùng

Với mỗi phần ETC, hỏi:

- Đã nằm trong PO mở nào chưa?
- Có actual hoặc accrual liên quan đã ghi không?
- Dự kiến thực hiện ở kỳ nào?
- Có cần cập nhật lượng, giá hoặc hủy nghĩa vụ cũ không?
- Ai xác nhận con số và tại thời điểm nào?

ETC có thể đúng ở thời điểm tuần trước nhưng trùng actual sau khi invoice mới được ghi. Khi refresh báo cáo, đồng bộ cả actual, commitment và forecast cutoff.

### 12.7. Bước 7 — Phân loại nguyên nhân và hành động

| Nhóm nguyên nhân | Ví dụ dấu hiệu | Hành động có thể xác định sau kiểm chứng |
|---|---|---|
| Phạm vi báo cáo | Category/currency/account khác nhau | Thống nhất bộ lọc và định nghĩa |
| Dữ liệu chủ | Chứng từ gán nhầm WBS/cost center | Xác định chứng từ bị ảnh hưởng và quy trình sửa |
| Ghi nhận kỳ | Công việc đã nhận nhưng chưa phản ánh đúng kỳ | Kế toán xem xét ghi nhận/điều chỉnh theo quy trình |
| Procurement | PR/PO dư hoặc phần chưa hoàn tất không rõ | Chủ nhiệm và mua hàng xác nhận nghĩa vụ |
| Khối lượng/giá | Cùng nguồn lực nhưng lượng hoặc đơn giá đổi | Phân tích driver và phê duyệt nếu cần |
| Tiến độ | Actual thấp nhưng ETC chuyển sang tương lai | Cập nhật lịch và dự báo |
| Luồng nội bộ | Thiếu activity allocation hoặc credit khác plan | Kiểm output, chứng từ và thứ tự closing |
| Forecast | ETC đã gồm commitment nhưng bị cộng thêm | Sửa mô hình tính và ghi định nghĩa |

Không dùng một bút toán phân bổ để làm hết chênh lệch chỉ vì quản lý muốn tổng bằng plan. Chênh lệch hợp lệ cần giải thích và hành động quản trị; dữ liệu sai cần sửa bằng nghiệp vụ phù hợp.

### 12.8. Bước 8 — Kết luận bằng chứng đã có, tách điều cần xác minh

Ví dụ kết luận phù hợp với ca:

> Actual YTD của P-LEARN-26 là 250 triệu, bằng plan YTD 250 triệu. WBS-A thấp hơn 12 và WBS-B cao hơn 12. Open commitment còn 100 triệu; phần việc ngoài commitment được ước tính 65 triệu, làm EAC đạt 415 triệu, vượt baseline 15 triệu. Cần xác minh các driver dự báo của WBS-B và phương án xử lý budget tại cấp WBS; tổng budget project chưa thay thế quyết định đó.

Không viết “WBS-A tiết kiệm 12” hoặc “WBS-B do giá mua tăng” khi chưa có bằng chứng tiến độ/giá.

## 13. Bảng chẩn đoán sai lệch thường gặp

| Dấu hiệu | Kiểm tra trước | Bằng chứng để kết luận |
|---|---|---|
| Plan trống nhưng actual có | Category, kỳ, object, nguồn planning, job | Một dòng plan đã biết ở nguồn và report |
| Plan tổng năm đúng nhưng YTD lệch | Phân kỳ/fiscal calendar | Tổng từng kỳ và file/dòng plan |
| Actual báo cáo A khác báo cáo B | Ledger, currency, account, statistical, cutoff | Cầu nối theo từng phần bị loại/khác |
| Commitment lớn hơn nhu cầu | PR–PO reference, open item, completion | Lịch sử giảm và xác nhận phần còn lại |
| Không có commitment dù PO mở | Kích hoạt, account assignment, loại đối tượng, nguồn report | Item hợp lệ và điều kiện cập nhật của release |
| Actual tăng khi invoice sau GR | Có phải tăng chi phí thật/variance hay đang đếm trùng? | Journal entries và PO history |
| % khác Excel nhưng tiền tuyệt đối khớp | Mẫu số và xử lý dấu/zero | Định nghĩa measure |
| Tổng project bằng hai lần tổng con | Aggregated/non-aggregated | Danh sách direct values không trùng |
| Cost center net vượt dù debit giảm | Credit allocation và output | Cầu nối debit/credit/net |
| Sender về 0 nên báo “không tốn chi phí” | Source cost và settlement | Actual nguồn và chứng từ chuyển |
| Forecast quá cao | ETC có bao gồm commitment/actual mới không | Mapping phần việc vào actual, PO hoặc ETC |
| Đang under plan nhưng cuối kỳ dự báo vượt | Phần future plan và ETC | Cầu nối YTD + phần tương lai |
| Budget report ít actual hơn cost report | Account groups và budget carrier | Tập tài khoản được kiểm soát |
| Kỳ này khác bản chốt trước | Backposting, allocation, revaluation | Danh sách delta từ lần trích trước |
| Nhiều công ty không hiện chart | Currency type và lựa chọn công ty | Chọn cơ sở tiền tệ phù hợp, giữ phạm vi |

Bảng là hướng điều tra, không phải căn cứ tự động sửa dữ liệu. Sau mỗi giả thuyết, tìm chứng từ hoặc dòng kế hoạch để xác nhận.

## 14. Bài tập độc lập: hai hạng mục cải tiến vận hành

Bài tập này độc lập với mọi ví dụ trước. Không cộng số liệu vào P-LEARN-26 hoặc CC-SUPPORT. Tự tính trước khi xem mục đáp án.

### 14.1. Dữ kiện

Dự án P-OPS-26 có hai WBS-X và WBS-Y. Chốt cuối kỳ 4/2026. Đơn vị triệu VND; công việc chỉ thuộc năm 2026.

Các giả định:

- Hai WBS là real cost objects; project cha chỉ tổng hợp, không có posting trực tiếp.
- Plan YTD và baseline toàn công việc thuộc cùng mốc đã phê duyệt.
- Actual cùng kỳ, currency và cơ sở đánh giá, trước settlement ra ngoài dự án.
- Commitment còn mở đã xác nhận tại cùng ngày chốt.
- Không có PR mở ngoài PO, project stock, thuế, ngoại tệ, doanh thu hoặc nguồn ngoài bảng.
- ETC bổ sung bên dưới **không gồm** commitment.
- Các PO còn lại dự kiến thực hiện đúng giá trị ghi trong bảng.
- So budget trong bài theo giả định assigned value = actual + commitment; không có ngoại lệ/cấp khác.
- Không có bút toán trùng hay nguồn statistical trong số tổng đã cho.

| Chỉ tiêu | WBS-X | WBS-Y |
|---|---:|---:|
| Baseline toàn công việc | 180 | 120 |
| Plan YTD kỳ 1–4 | 100 | 80 |
| Actual YTD | 90 | 96 |
| Giá trị PO thuộc WBS | 100 | 60 |
| Phần PO đã thực hiện và đã nằm trong actual | 50 | 40 |
| Open commitment | 50 | 20 |
| ETC bổ sung ngoài commitment | 30 | 14 |
| Budget hiện hành | 190 | 130 |

Ngoài phần PO đã thực hiện, actual của X có nguồn khác 40 và actual của Y có nguồn khác 56. Những khoản này không còn commitment tương ứng trong bài.

### 14.2. Yêu cầu

1. Tính Δ YTD và Δ/plan của từng WBS và project.
2. Tính actual + open commitment cho từng WBS và project.
3. Tính ETC tổng, EAC và chênh EAC − baseline.
4. Lập cầu nối từ Δ YTD và chênh phần tương lai đến chênh cuối công việc.
5. Tính khoảng budget còn lại theo giả định, rồi phân biệt với budget − EAC.
6. Một người tính actual project + nguyên giá cả hai PO. Họ ra bao nhiêu và trùng phần nào?
7. Một người cộng project actual với actual hai WBS. Họ ra bao nhiêu và sai ở mức tổng hợp nào?
8. Nếu ETC tổng đã được cung cấp là 114, có được tính EAC = actual + commitment + 114 không?
9. Có thể kết luận WBS-X đã tiết kiệm chắc chắn 10 và WBS-Y lãng phí 16 không? Cần xác minh gì?
10. App hiển thị actual − plan = +16 cho WBS-Y nhưng tỷ lệ là khoảng 16,67%. Có thể là do đâu?
11. Một dòng 12 đã chịu chi phí thực tại cost center và đồng thời hiển thị thống kê ở đối tượng sự kiện. Tổng chi phí thực của riêng phát sinh này là bao nhiêu?
12. Nêu một kết luận quản trị ngắn, có cả tình trạng hiện tại và dự báo.

### 14.3. Mẫu bảng tự làm

| Đối tượng | Plan YTD | Actual | Δ YTD | Open commitment | Actual + commitment | EAC | EAC − baseline |
|---|---:|---:|---:|---:|---:|---:|---:|
| X | ? | ? | ? | ? | ? | ? | ? |
| Y | ? | ? | ? | ? | ? | ? | ? |
| Project tổng | ? | ? | ? | ? | ? | ? | ? |

Ghi riêng công thức tỷ lệ và định nghĩa ETC. Không trộn chỉ tiêu YTD với toàn vòng đời trong cùng tên cột.

## 15. Đáp án tự đối chiếu

### 15.1. Plan/actual YTD

~~~text
X:
  Δ = 90 - 100 = -10
  Δ/plan = -10 / 100 = -10%

Y:
  Δ = 96 - 80 = +16
  Δ/plan = 16 / 80 = +20%

Project:
  Plan = 100 + 80 = 180
  Actual = 90 + 96 = 186
  Δ = 186 - 180 = +6
  Δ/plan = 6 / 180 ≈ +3,33%
~~~

Không lấy trung bình −10% và +20% để báo project +5%. Phải dùng tổng chi phí và tổng plan tương đương.

### 15.2. Commitment và EAC

| Đối tượng | Actual | Open commitment | Actual + commitment | ETC ngoài commitment | ETC tổng | EAC |
|---|---:|---:|---:|---:|---:|---:|
| X | 90 | 50 | 140 | 30 | 80 | 170 |
| Y | 96 | 20 | 116 | 14 | 34 | 130 |
| **Project** | **186** | **70** | **256** | **44** | **114** | **300** |

EAC X thấp hơn baseline 10; EAC Y cao hơn baseline 10. Project EAC 300 bằng baseline 300 nhưng hai hạng mục có biến động ngược chiều.

### 15.3. Cầu nối thời gian

~~~text
X:
  Plan phần sau kỳ 4 = 180 - 100 = 80
  Actual YTD - plan YTD = -10
  ETC tổng - plan phần sau = 80 - 80 = 0
  EAC - baseline = -10 + 0 = -10

Y:
  Plan phần sau kỳ 4 = 120 - 80 = 40
  Actual YTD - plan YTD = +16
  ETC tổng - plan phần sau = 34 - 40 = -6
  EAC - baseline = 16 - 6 = +10

Project:
  Plan phần sau = 300 - 180 = 120
  Chênh YTD = +6
  Chênh tương lai = 114 - 120 = -6
  Chênh cuối dự báo = 0
~~~

Project đang có actual YTD cao hơn 6 nhưng dự báo phần còn lại thấp hơn phần plan tương lai 6. Dự báo này cần chủ nhiệm xác nhận; nó không tự được bảo đảm chỉ bởi số học.

### 15.4. Budget và các phép cộng trùng

| Đối tượng | Budget | Actual + commitment | Khoảng còn lại giả định | Budget − EAC |
|---|---:|---:|---:|---:|
| X | 190 | 140 | 50 | 20 |
| Y | 130 | 116 | 14 | 0 |
| **Project** | **320** | **256** | **64** | **20** |

64 và 20 trả lời hai câu khác nhau. 64 là khoảng còn lại sau actual/commitment theo giả định; 20 còn tính đến ETC dự báo chưa nằm trong commitment.

Các cách cộng sai:

~~~text
Actual + PO gốc = 186 + 100 + 60 = 346
Số đúng actual + open commitment = 256
Phần đếm trùng = 346 - 256 = 90
              = PO đã thực hiện 50 + 40

Project actual + hai WBS = 186 + 90 + 96 = 372
Số đúng actual project = 186

Actual + commitment + ETC tổng = 186 + 70 + 114 = 370
Số đúng EAC = 186 + 114 = 300
Phần trùng commitment = 70
~~~

### 15.5. Tiết kiệm, tỷ lệ và statistical

Không kết luận chắc chắn X tiết kiệm hoặc Y lãng phí chỉ từ actual. Cần tiến độ, phạm vi đã hoàn thành, lượng/giá, tính đủ của actual và độ tin cậy của ETC. Trong dữ kiện, EAC cho thấy X dự báo thấp hơn baseline 10 và Y dự báo cao hơn 10; nguyên nhân vẫn cần xác minh.

Tỷ lệ khoảng 16,67% ở Y có thể là +16/actual 96, trong khi quy ước của bài là +16/plan 80 = 20%. Trước khi gọi là lỗi, đọc định nghĩa measure và xử lý dấu/zero của report cụ thể.

Phát sinh real 12 đồng thời hiển thị statistical 12 có tổng chi phí thực 12 trong phạm vi riêng đó, không phải 24.

### 15.6. Kết luận quản trị mẫu

> P-OPS-26 có actual YTD 186 triệu, cao hơn plan YTD 6 triệu. Commitment còn mở 70 triệu và phần việc ngoài commitment dự kiến 44 triệu, đưa EAC về 300 triệu, bằng baseline tổng. WBS-Y dự báo vượt baseline 10 triệu, bù bởi X dự báo thấp hơn 10 triệu; cần xác nhận tiến độ và ETC của từng hạng mục trước khi xem đây là kết quả cuối cùng.

Kết luận giữ rõ actual, commitment, forecast và giới hạn bằng chứng. Nó không làm mất rủi ro của Y chỉ vì tổng EAC đang bằng baseline.

## 16. Mẫu bàn giao một kết quả theo dõi có thể truy vết

~~~text
Câu hỏi quản trị:
Edition/release, report/app/variant:
Company code, controlling area:
Object/hierarchy và mức direct/aggregated:
Fiscal year, kỳ, ngày chốt:
Ledger/valuation, currency type, currency, đơn vị:
Plan version/category và ngày phê duyệt:

Định nghĩa chỉ tiêu:
  Actual gồm/loại những nguồn nào:
  Real/statistical:
  Gross/net sau allocation/settlement:
  Commitment lấy từ đâu, còn mở tại thời điểm nào:
  ETC đã gồm commitment hay chưa:
  Công thức variance và %:

Kết quả:
  Plan YTD:
  Actual YTD:
  Δ YTD:
  Open commitment:
  ETC còn lại:
  EAC và chênh baseline:
  Budget/assigned value theo phạm vi kiểm soát:

Bằng chứng:
  Dòng plan và log/job liên quan:
  Actual line items và chứng từ nguồn:
  PR/PO/item/account-assignment line:
  Chứng từ allocation/settlement/reversal:
  Cầu nối chênh lệch giữa các báo cáo:

Hành động:
  Sai dữ liệu hay biến động nghiệp vụ:
  Điều đã xác minh:
  Điều còn cần xác minh:
  Người xử lý, thời hạn và mốc cập nhật:
~~~

Một báo cáo hoàn chỉnh không chỉ có bốn cột plan, actual, commitment và variance. Nó phải cho biết các cột được hình thành từ đâu, có cùng phạm vi hay không, phần chênh nào đã giải thích được và quyết định nào cần người phụ trách xác nhận.
