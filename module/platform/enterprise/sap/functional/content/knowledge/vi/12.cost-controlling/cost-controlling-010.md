# Đối chiếu số liệu FI với CO và giải thích các khác biệt theo mô hình dữ liệu

## 1. Mục đích của việc đối chiếu

Một báo cáo FI cho tổng chi phí 1.000 triệu VND, còn báo cáo cost center chỉ có 650 triệu VND. Chênh lệch 350 chưa chứng minh dữ liệu bị thiếu hoặc giao diện FI–CO có lỗi. Báo cáo FI có thể bao gồm khoản được thiết kế chỉ phục vụ kế toán tài chính; báo cáo cost center có thể bỏ ngoài các chi phí thực đang nằm trên internal order hoặc WBS. Muốn kết luận, phải xác định hai con số đang đo cùng tập giao dịch hay hai phạm vi khác nhau.

Bài thuộc chương **Kiểm soát chi phí** của **SAP_FUNCTIONAL**. Trọng tâm là đối chiếu dữ liệu chủ, chứng từ và báo cáo trong FI/CO, đồng thời giải thích sự khác nhau giữa mô hình ERP/ECC và SAP S/4HANA. Khi phát hiện sai lệch, người thực hiện phải xác định đúng lớp gây lỗi: nghiệp vụ nguồn, dữ liệu chủ, cập nhật tích hợp, lựa chọn báo cáo hay hệ thống trích xuất.

Sau bài học, người học cần có khả năng:

- Phân biệt đối chiếu giữa các nơi lưu dữ liệu riêng với đối chiếu hai báo cáo đọc cùng dòng dữ liệu.
- Chọn cùng company code, kỳ, ledger, currency, tài khoản và loại giá trị trước khi so tổng.
- Giải thích primary costs, secondary costs, đối tượng thực và đối tượng thống kê trong phép đối chiếu.
- Đọc chứng từ theo entry view hoặc general ledger view đúng mục đích.
- Lập bảng cầu nối từ phạm vi FI đến phạm vi CO và tách phần chênh lệch đã giải thích khỏi phần chưa rõ.
- Nhận diện một sai lệch cập nhật thực sự trong mô hình ECC có real-time integration.
- Kiểm chứng correction bằng dòng chứng từ và phạm vi đã chuẩn hóa, không dùng bút toán cân đối tùy ý.

Các company code, account, đối tượng và số tiền trong bài là **giả định phục vụ học tập**. Không có bộ dữ liệu thực hành riêng được giao. Các ca độc lập không được cộng số dư với nhau; các tài khoản minh họa không đại diện một danh mục chuẩn hoặc hệ thống tài khoản pháp định.

## 2. Trước tiên phải biết mô hình dữ liệu đang dùng

### 2.1. Không gọi mọi hệ thống là cùng một mô hình FI–CO

| Mô hình | Đặc điểm cần hiểu khi đối chiếu | Câu hỏi ưu tiên |
|---|---|---|
| SAP ERP/ECC với classic G/L | FI và CO có các cấu trúc chứng từ/dữ liệu riêng; reconciliation ledger có thể phục vụ các yêu cầu điều hòa luồng CO liên quan FI và báo cáo | Hệ thống có dùng reconciliation ledger không, luồng nào phải được chuyển và đã xử lý chưa? |
| SAP ERP/ECC với New G/L | Có cơ chế real-time integration cho những luồng CO có liên quan đến các chiều FI theo cấu hình | Document có thuộc phạm vi chuyển không, đã tạo FI document hay đang nằm trong postprocessing? |
| SAP S/4HANA với Universal Journal | Các giao dịch thực tế kế toán liên quan FI và CO được tích hợp trong journal entry/ACDOCA | Hai báo cáo có cùng ledger, currency, account, object, loại giá trị và mức chi tiết không? |
| Báo cáo từ kho dữ liệu hoặc hệ thống nhận bản sao | Có thêm quy trình trích xuất, mapping và thời điểm tải ngoài hệ thống nguồn | Đang so dữ liệu nguồn hay dữ liệu tải sang, cùng cutoff và cùng biến đổi chưa? |

Không suy nền tảng chỉ từ việc người dùng có SAP GUI hoặc Fiori. Cần xác nhận sản phẩm, release, cách triển khai và mô hình kế toán đã kích hoạt trong chính phạm vi được kiểm tra.

### 2.2. Classic G/L và New G/L không có cùng cơ chế điều hòa

Trong classic G/L, reconciliation ledger có thể được dùng cho reconciliation postings giữa CO và FI, cùng các báo cáo cost element. Khi dùng New G/L, real-time integration thay thế cơ chế reconciliation postings đó; reconciliation ledger vẫn có thể được giữ cho mục đích báo cáo theo cấu hình. [SAP ERP – Changed Standard Processes](https://help.sap.com/docs/SAP_ERP/17ec785ed2294431b933daf9a926af80/2e78d0531d8b4208e10000000a174cb4.html?q=create+report+transaction).

Điều này không có nghĩa mọi giao dịch nội bộ CO trong ECC đều phải tạo thêm một khoản chi phí mới trên FI. Phải hiểu giao dịch nào ảnh hưởng company code, functional area hoặc các chiều báo cáo tài chính liên quan. Một phép chuyển nội bộ có thể không đổi tổng chi phí công ty nhưng đổi cách chi phí phân bố giữa các chiều FI cần theo dõi.

Vì vậy, không dùng câu “ECC luôn phải chạy reconciliation ledger cuối kỳ” để hướng dẫn mọi hệ thống. Cũng không bỏ qua postprocessing chỉ vì hệ thống có tên real-time integration.

### 2.3. Universal Journal thay đổi bản chất vấn đề

SAP S/4HANA ghi dữ liệu thực tế FI và CO trong Universal Journal, với ACDOCA là cấu trúc dòng trung tâm. Mục tiêu là loại bỏ nhu cầu ghép khớp hai kho actual FI và CO tách rời như trước. [SAP Learning – Discussing the Universal Journal](https://learning.sap.com/courses/outlining-cost-management-and-profitability-analysis/discussing-the-concept-of-the-universal-journal_f62cf151-5562-44f5-8ff6-df16fb232e94).

Điều này cần được hiểu đúng: một journal entry trong phạm vi tích hợp không chờ một bản ghi CO độc lập khác để “đồng bộ sau”. Tuy nhiên, hai báo cáo vẫn có thể dùng bộ lọc, phép đo, quyền và cách trình bày khác nhau. Bài học sử dụng từ “đối chiếu FI với CO” cả cho việc kiểm tra **hai cách nhìn nghiệp vụ trên dữ liệu tích hợp**, không hàm ý phải tái tạo một bước điều hòa kỹ thuật kiểu ECC trong S/4HANA.

Không tạo một bút toán FI bổ sung chỉ vì báo cáo cost center và báo cáo P&L đang không bằng nhau. Nếu nguyên nhân là phạm vi chọn, bút toán bổ sung sẽ làm sai số liệu vốn đã đúng.

### 2.4. Không mở rộng phạm vi tích hợp quá mức

Universal Journal không có nghĩa mọi dữ liệu kế hoạch, mọi giá trị thống kê, mọi báo cáo ngoài SAP và mọi biến thể CO-PA đều là cùng một tập actual journal entries. SAP phân biệt margin analysis với costing-based CO-PA; không coi mọi báo cáo profitability là một báo cáo account-based đồng nhất với P&L.

Cần ghi rõ đang kiểm tra actual accounting, plan, target, statistical hay một giá trị phân tích khác. Nếu một báo cáo trình bày chi phí mục tiêu hoặc dự toán, mục đích có thể chính là so sánh nó với actual chứ không yêu cầu hai số bằng nhau.

## 3. Xác định “bằng nhau” ở mức nào

### 3.1. Tổng công ty, tài khoản và đối tượng là ba phép kiểm khác nhau

Một phép allocation nội bộ có thể giữ tổng chi phí công ty nhưng đổi trách nhiệm giữa cost center. Vì thế:

- Tổng company code bằng nhau chưa chứng minh từng functional area hoặc cost center bằng nhau.
- Tổng theo account bằng nhau chưa chứng minh đúng receiver.
- Tổng theo receiver bằng nhau chưa chứng minh giữ đúng bản chất chi phí.
- Tổng Nợ/Có cân chưa chứng minh đã chọn đúng loại giá trị hoặc loại trừ thống kê.

Ví dụ, 50 triệu được chuyển từ bộ phận quản trị sang bán hàng. Nếu FI còn trình bày ở quản trị, CO đã trình bày ở bán hàng, tổng cả hai vẫn có thể là 200. Sai lệch chỉ xuất hiện khi tách theo functional area. Đối chiếu chỉ một dòng grand total sẽ bỏ qua vấn đề.

### 3.2. Xác định trước thước đo cần đối chiếu

| Thước đo | Cách hiểu đúng | Nguy cơ nếu chọn sai |
|---|---|---|
| Chi phí primary ban đầu | Các dòng phản ánh nguồn chi phí theo account/cost element thích hợp | Bỏ qua dòng giảm hoặc chi phí nội bộ cần có trong trách nhiệm sau phân bổ |
| Chi phí thuần sau allocation | Bao gồm debit/credit nội bộ thuộc phạm vi và dấu đúng | Cộng debit receiver như chi phí phát sinh mới |
| P&L của company code | Phạm vi tài khoản kết quả và cách trình bày đã chọn | So toàn P&L với riêng báo cáo cost center |
| Giá trị trên một CO object | Phần chi phí/doanh thu của đối tượng theo loại giá trị và kỳ | Coi số dư order là toàn bộ chi phí công ty |
| Giá trị thống kê | Thông tin bổ sung gắn với đối tượng thống kê | Cộng vào giá trị thực thành chi phí kép |
| Chênh lệch actual/plan | Kết quả so hai loại dữ liệu theo mục đích kế hoạch | Gọi mọi chênh lệch là lỗi tích hợp |

Không lấy số dư của toàn bộ journal entry gồm cả đối ứng phải trả để so với chi phí CO. Một hóa đơn có tổng Nợ/Có bằng 0 nhưng expense là 100. CO cost report đang đo phần chi phí, không đo tổng algebraic của mọi account trên chứng từ.

### 3.3. Định nghĩa phạm vi trước khi tính chênh lệch

Một câu xác định phạm vi tốt có dạng:

> Đối chiếu chi phí actual thuần của company code 7101, kỳ 09/N, ledger 0L, VND, trên tập account đã được duyệt là liên quan CO; bao quát các đối tượng thực cost center, internal order và WBS, gồm debit và credit thuộc kỳ; không cộng đối tượng thống kê.

Sau khi khóa phạm vi mới định nghĩa:

```text
Chênh lệch cần điều tra = Giá trị FI đã chuẩn hóa − Giá trị CO đã chuẩn hóa
```

Nếu hai số chưa cùng thước đo và đơn vị, phép trừ chưa có ý nghĩa kiểm soát.

## 4. Bộ khóa đối chiếu bắt buộc phải ghi

### 4.1. Phạm vi tổ chức và dữ liệu

| Nhóm khóa | Những gì cần ghi | Ví dụ giả định |
|---|---|---|
| Hệ thống | Nguồn, môi trường/client, release, cách triển khai | S/4HANA kiểm thử U710 |
| Tổ chức | Company code, controlling area, chart; các chiều chi tiết nếu cần | 7101 / CU71 / ZU71 |
| Thời gian | Năm tài chính, kỳ, posting date; cutoff trích xuất | Kỳ 09/N, dữ liệu đến thời điểm đã thống nhất |
| Ledger/valuation | Ledger, ledger group, cách định giá hoặc accounting principle liên quan | Ledger 0L theo giả định ca |
| Currency | Currency type, mã tiền tệ, amount field/đơn vị hiển thị | Company-code currency VND, triệu VND |
| Loại dữ liệu | Actual, plan, target, statistical; version/category nếu có | Actual real values |
| Account scope | Account/cost element list, group, interval, hierarchy | Danh sách đã mở rộng của nhóm được chọn |
| Object scope | Cost center, real order, WBS, profitability object phù hợp | Tất cả đối tượng thực trong phạm vi |
| Giao dịch | Source reference, journal/document, business transaction, reversal | Dòng nguồn và dòng correction có liên hệ |
| Quyền/report | Ứng dụng, variant, bộ lọc ẩn, quyền tổ chức | Cùng phạm vi người dùng được cấp quyền xem |

Không phải mọi báo cáo đều có một trường tên ledger hoặc version giống nhau. Phải hiểu nguồn và ngữ nghĩa của báo cáo, không chỉ sao chép chuỗi tham số từ màn hình khác.

### 4.2. Những cặp thời gian dễ bị nhầm

Posting date quyết định kỳ ghi nhận theo quy tắc kế toán của giao dịch. Document date, entry date và ngày tải dữ liệu là các thời điểm khác. Một chứng từ có posting date 30/09/N nhưng entry date 02/10/N có thể thuộc chi phí tháng 9 trong báo cáo theo posting date.

Nếu FI chọn posting date tháng 9 còn bản trích CO chọn entry date tháng 9, chứng từ nhập đầu tháng 10 có thể bị loại ở một bên. Điều cần sửa đầu tiên là điều kiện chọn. Không chuyển posting date của chứng từ đúng chỉ để hai báo cáo đang lọc khác nhau trông bằng nhau.

Nếu một bên là báo cáo trực tiếp trong SAP còn bên kia là warehouse mới tải đến hôm qua, phải đối chiếu theo cùng cutoff hoặc đo riêng phần chưa tải. Không gọi độ trễ pipeline ngoài hệ thống nguồn là FI và CO của Universal Journal tự lưu hai bản actual lệch nhau.

### 4.3. Currency type quan trọng hơn hình thức số

Một giao dịch 1.000 USD có thể đồng thời mang giá trị tương ứng bằng VND theo cấu hình. Không lấy “1.000” từ transaction currency so với “25.000.000” ở company-code currency rồi ghi chênh lệch số học như một lỗi.

Ngay cả khi cả hai báo cáo cùng ghi “VND”, vẫn cần biết đó là giá trị lưu theo currency type nào hay số được chuyển đổi lúc chạy báo cáo. Cách làm tròn, quy đổi và đơn vị hiển thị có thể khác. Muốn so, chọn cùng cơ sở tiền tệ hoặc lập cầu nối quy đổi có tỷ giá, ngày và quy tắc rõ ràng.

## 5. Đọc mô hình dữ liệu ở mức cần thiết cho người functional

### 5.1. ACDOCA không xóa vai trò của mọi bảng hoặc view khác

Trong S/4HANA, ACDOCA là nơi tích hợp các dòng actual kế toán của FI/CO trong phạm vi Universal Journal. Nhưng BKPF và BSEG vẫn tồn tại; không phải mọi bảng kế toán đều bị thay. Dữ liệu thống kê và target cũng có những cấu trúc riêng còn được sử dụng theo mô hình. [SAP – Universal Journal: FAQ](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3eb1567cf97543c08087efb0936964e6/8b8e5695c4dc4749a706f9fa2f6bda92.html).

Vì vậy, không dùng một câu “tất cả đều ở ACDOCA” để bỏ qua ngữ nghĩa của nguồn báo cáo. Tên một bảng/compatibility view quen từ ECC cũng không đủ chứng minh ứng dụng đang đọc một kho actual CO độc lập như trước.

Người functional không cần bắt đầu bằng truy vấn toàn bộ bảng. Ưu tiên ứng dụng và report được hỗ trợ, sau đó dùng thông tin kỹ thuật để giải thích nguồn và giao đúng yêu cầu cho nhóm kỹ thuật khi cần.

### 5.2. Entry view và general ledger view không phải hai bản chứng từ cần ép giống từng dòng

Entry view trình bày các dòng nhập hoặc chuyển từ ứng dụng nguồn. General ledger view áp dụng theo ledger và có thể gồm các dòng split hoặc clearing được tạo thêm. Do đó, số lượng dòng và một số chiều hiển thị có thể khác. [SAP – Document Display](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/e950d7531a4d424de10000000a174cb4-760.html).

Document splitting có thể chia các dòng theo profit center/segment và tạo dòng cân đối phù hợp. Không suy rằng dòng được split là chi phí kinh tế mới. Cần so account, amount và chiều thích hợp sau khi quy về cùng mức chi tiết.

Một khoản phải trả tổng 100 ở entry view có thể được trình bày theo hai segment trong ledger view. Điều này không có nghĩa FI đã ghi nợ nhà cung cấp hai lần hoặc CO có thêm 100 chi phí.

### 5.3. Không kiểm tra BSEG–ACDOCA bằng giả định một dòng đổi một dòng

SAP có tài liệu về các trường cost center, order hoặc profit center có giá trị ở ACDOCA nhưng trống ở BSEG trong những tình huống liên quan. Bởi vậy, một trường trống trong một nguồn không tự chứng minh chiều quản trị thiếu trong Universal Journal. [SAP KBA 3356895 – Certain fields are updated in ACDOCA but not in BSEG](https://userapps.support.sap.com/sap/support/knowledge/en/3356895).

Tài liệu kỹ thuật do SAP công bố cũng giải thích BSEG giữ vai trò dòng nghiệp vụ tài chính vận hành; với một số giao dịch không có phần vận hành đó, việc cập nhật BSEG có thể được bỏ qua. Không đòi mỗi dòng ACDOCA đều phải có một dòng BSEG tương ứng rồi tạo điều chỉnh vì “thiếu BSEG”. [SAP Community, bài do SAP viết – 999: The Number of the BSEG](https://community.sap.com/t5/enterprise-resource-planning-blog-posts-by-sap/999-the-number-of-the-bseg/bc-p/13726749).

Nếu cần đối chiếu kỹ thuật, phải xác định khóa và cardinality theo đúng loại chứng từ, ledger, dòng và cấu trúc nguồn. Không join chỉ theo document number mà bỏ company code/năm tài chính, cũng không join một header nhiều dòng với một bảng chi tiết khác rồi cộng amount bị nhân lên.

### 5.4. Actual và plan có thể được quản lý theo nguồn khác

Trong mô hình planning S/4HANA được SAP mô tả, ACDOCP là cấu trúc plan data; dữ liệu kế hoạch có thể được trao đổi với SAP Analytics Cloud theo kiến trúc triển khai. Actual không tự bằng plan và không dùng chung nhãn “chi phí” để bỏ qua plan category/version. [SAP – Architecture Overview: Financial Planning](https://help.sap.com/docs/SAP_S4HANA_CLOUD/1cbcff7ccd35405ab445b223c1ab1588/f900a12c7abf4c91957478cd6f6e48e8.html?locale=en-us).

Một báo cáo actual/plan có hai cột khác nhau là hành vi bình thường. Nếu mục tiêu là đối chiếu actual FI với actual CO, chọn đúng actual trước khi lập bất kỳ bridge nào.

## 6. Các khác biệt nghiệp vụ phải giải thích trước khi gọi là lỗi

### 6.1. Phạm vi tài khoản FI không tự bằng phạm vi cost element

Một báo cáo P&L có thể chứa những account không được thiết kế vận hành như cost account trong CO. Ngược lại, báo cáo quản trị sau allocation có thể dùng cả secondary cost accounts. Muốn so phải có danh sách account và lý do đưa vào/loại ra rõ ràng.

Với S/4HANA, đọc account type và cost element category theo mục đích sử dụng. Không mặc định mọi P&L account đều phải là Primary Costs or Revenue. Nếu một account được thiết kế FI-only, việc không xuất hiện trong báo cáo chi phí CO có thể là đúng. Nếu yêu cầu nghiệp vụ đã duyệt đòi liên quan CO nhưng master đang không phù hợp, đó mới là phát hiện cần xử lý ở lớp master/quy trình.

Các account bảng cân đối như phải trả, phải thu, tiền hoặc thuế không tự thuộc tổng chi phí CO cần đối chiếu. Một báo cáo tổng phát sinh toàn bộ G/L không thể so trực tiếp với báo cáo cost center rồi yêu cầu bằng nhau.

### 6.2. Primary và secondary phải được đọc theo dấu và phạm vi

Chi phí mua ngoài 100 được ghi tại cost center gửi. Assessment chuyển 80 sang cost center nhận bằng secondary account, nên có credit sender −80 và debit receiver +80. Trong phạm vi kín hai đối tượng:

```text
Chi phí nguồn       = +100
Luồng nội bộ        = −80 + 80 = 0
Chi phí thuần chung = 100 − 80 + 80 = 100
```

Nếu chỉ cộng primary 100 với secondary debit receiver 80, người dùng sẽ báo 180. Đây là sai phép đo, không phải mặc định FI thiếu 80 chi phí.

Nếu chỉ chọn receiver, giá trị 80 là chi phí nhận trong phạm vi receiver, không phải toàn bộ chi phí kinh tế mới phát sinh của công ty. Nếu sender hoặc credit nằm ngoài company code/group đang chọn, cần mở rộng scope hoặc đưa phần ngoài vào bridge. Không yêu cầu mọi báo cáo cục bộ tự có tổng secondary bằng 0.

### 6.3. Cost center không bao quát mọi đối tượng CO

Chi phí có thể gán thực vào internal order hoặc WBS thay vì cost center theo thiết kế. Profitability segment và các đối tượng khác cũng có vai trò riêng trong những quy trình phù hợp. Một báo cáo chỉ chọn cost center không đại diện toàn bộ management accounting.

Phải đọc account assignment thực của dòng, không chỉ những trường đang xuất hiện trên màn hình. Khi một dòng có cả cost center và order, cần biết đối tượng nào nhận real values và đối tượng nào chỉ nhận statistical values trong nghiệp vụ đó.

### 6.4. Đối tượng thống kê không tạo thêm chi phí kinh tế

SAP phân biệt real order với statistical order: statistical order có thể dùng để theo dõi thông tin cùng chi phí thực ở cost center. Hai nơi hiển thị không đồng nghĩa có hai khoản chi phí thực độc lập. [SAP – Real and Statistical Orders](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361880494.html).

Ca độc lập ST720: một hóa đơn 40 triệu VND được ghi nhận chi phí thực tại CC-ST72 và đồng thời theo dõi ở statistical order SO-ST72. Không có allocation hoặc luồng khác.

| Nơi nhìn dữ liệu | Loại giá trị trong dữ kiện | Số hiển thị |
|---|---|---:|
| FI expense | Chi phí actual của chứng từ | 40 |
| CC-ST72 | Real cost | 40 |
| SO-ST72 | Statistical cost để theo dõi | 40 |

Tổng chi phí kinh tế là 40, không phải 80. Khi lập một báo cáo gom cost center và order, cần tách vai trò real/statistical. Không xóa statistical order hoặc ghi credit 40 chỉ vì phép cộng sai đã tạo “chênh lệch”.

Ở một số nghiệp vụ khác, real order mới là đối tượng nhận thực còn cost center được ghi thống kê. Phải đọc đúng logic của dòng, không suy rằng cost center luôn là real object chỉ vì tên báo cáo là “cost report”.

### 6.5. Capitalization, WIP và các bước đánh giá cần bridge riêng

Chi phí tích lũy trên order không phải lúc nào bằng expense cuối cùng trên P&L. Settlement sang asset, ghi nhận WIP hoặc các bước đánh giá được thiết kế có thể thay đổi cách giá trị được trình bày ở FI. Muốn đối chiếu phải bao quát những dòng xử lý đó và trạng thái của chúng.

Ví dụ độc lập, theo dữ kiện đã duyệt: order có 500 triệu chi phí nguồn, trong đó 200 được chuyển sang tài sản, 300 tiếp tục là expense. Một báo cáo chỉ liệt kê gross source cost 500 khác P&L expense thuần 300 là điều có thể giải thích bằng phần vốn hóa 200. Không cộng thêm asset 200 vào expense 500 để báo tổng chi phí 700.

Đây là ví dụ về bridge phạm vi và thước đo, không phải tiêu chuẩn xác định được vốn hóa. Khi kiểm tra hệ thống thực, phải đọc quy trình, account determination, chứng từ settlement và giá trị FI-AA/WIP phù hợp, không tự suy một phần chênh lệch là vốn hóa chỉ vì khớp số tiền.

## 7. Ca chính S/4HANA: từ FI 1.000 đến cost center 650

### 7.1. Đề bài và dữ kiện đầy đủ

Doanh nghiệp giả định dùng môi trường kiểm thử U710, company code 7101, controlling area CU71, operating chart ZU71. Tất cả số tiền dưới đây bằng **triệu VND**, actual kỳ 09/N, ledger 0L, cùng company-code currency. Đối chiếu sau khi các nghiệp vụ của ca đã ghi sổ, cùng cutoff.

Không có thuế, tỷ giá, liên công ty, capitalization, WIP, target, plan hoặc statistical posting trong ca chính. Không có tài khoản hay đối tượng khác ngoài các dòng đã nêu.

Báo cáo FI chi phí có bốn account:

| Account giả định | Nội dung | Chức năng theo thiết kế ca | FI expense |
|---|---|---|---:|
| 611710 | Vật tư tiêu dùng | Primary cost liên quan CO | 400 |
| 622710 | Chi phí nhân sự | Primary cost liên quan CO | 300 |
| 642710 | Dịch vụ mua ngoài | Primary cost liên quan CO | 200 |
| 811710 | Khoản ngoài hoạt động | FI-only theo thiết kế đã duyệt của ca | 100 |
| Tổng FI đang được người dùng so sánh | | | **1.000** |

811710 là mã minh họa; không suy từ chữ số đầu rằng mọi account tương tự đều có cùng chức năng. Việc FI-only là **dữ kiện đã được xác nhận của ca**, không phải cách xử lý tự chọn để làm hết chênh lệch.

900 primary costs liên quan CO được gán thực như sau:

| Account | Cost center | Real internal orders | WBS thực | Tổng liên quan CO |
|---|---:|---:|---:|---:|
| 611710 | 300 | 100 | 0 | 400 |
| 622710 | 240 | 40 | 20 | 300 |
| 642710 | 110 | 60 | 30 | 200 |
| Tổng | **650** | **200** | **50** | **900** |

Trong 650 primary tại cost centers, CC-SV71 có 150 và các cost center còn lại có tổng 500. Một assessment nội bộ hợp lệ chuyển 120 từ CC-SV71 sang các cost center còn lại bằng secondary account 942710. Tất cả sender và receiver của assessment đều nằm trong phạm vi cost center của ca.

Sau assessment:

- CC-SV71 có primary 150 và secondary credit −120, thuần 30.
- Các cost center còn lại có primary 500 và secondary debit +120, thuần 620.
- Internal orders và WBS không tham gia assessment này, vẫn là 200 và 50.
- Không có run hoặc correction khác.

Người dùng đang so báo cáo FI tổng 1.000 với báo cáo cost center thuần 650 và gọi 350 là “CO thiếu cập nhật”.

### 7.2. Tự giải trước khi đọc lời giải

Hãy trả lời:

1. Báo cáo FI và cost center đang khác nhau ở những phạm vi nào?
2. Bridge nào đưa 1.000 về 650 mà không tạo bút toán?
3. Nếu mở rộng CO sang orders và WBS thì tổng phù hợp là bao nhiêu?
4. Assessment 120 có tạo thêm chi phí toàn công ty không?
5. Nếu chỉ cộng tất cả primary và secondary debit, người dùng sẽ thấy bao nhiêu?
6. Vì sao tổng cost center 650 vẫn chưa chứng minh từng cost center đúng?

### 7.3. Bridge từ phạm vi FI đến phạm vi cost center

| Bước chuẩn hóa | Giá trị điều chỉnh | Số còn lại | Căn cứ |
|---|---:|---:|---|
| FI expense theo phạm vi ban đầu | | 1.000 | Bốn account đã nêu |
| Loại khoản FI-only ngoài phạm vi CO | −100 | 900 | 811710 được thiết kế FI-only |
| Loại real orders vì báo cáo đích chỉ xem cost center | −200 | 700 | Dòng real account assignment trên orders |
| Loại WBS vì báo cáo đích chỉ xem cost center | −50 | 650 | Dòng real account assignment trên WBS |
| Secondary thuần trong toàn bộ cost centers | 0 | **650** | Credit −120 và debit +120 cùng nằm trong phạm vi |

350 là chênh lệch phạm vi đã được giải thích: 100 FI-only + 200 orders + 50 WBS. Trong dữ kiện này, chưa có phần chưa giải thích cần một bút toán correction.

Bridge không “xóa” 350 khỏi sổ kế toán. Nó làm rõ lý do báo cáo cost center không bao quát những giá trị đó.

### 7.4. Bridge theo hướng toàn bộ CO real costs

Nếu mục tiêu là so FI CO-relevant với toàn bộ CO real costs của ca:

```text
FI trong phạm vi CO       = 1.000 − 100 = 900
CO real cost center      = 650
CO real internal orders  = 200
CO real WBS              = 50
CO real toàn phạm vi     = 650 + 200 + 50 = 900

Residual = 900 − 900 = 0
```

Đây là phép so cùng phạm vi. Không phải vì gọi báo cáo là FI và CO mà mọi subtotal phải giống nhau trước chuẩn hóa.

### 7.5. Kiểm tra riêng assessment

| Nhóm đối tượng | Primary | Secondary thuần | Chi phí thuần |
|---|---:|---:|---:|
| CC-SV71 | 150 | −120 | 30 |
| Các cost center còn lại | 500 | +120 | 620 |
| Toàn bộ cost centers | 650 | 0 | **650** |

Tổng 650 đúng chưa chứng minh trách nhiệm giữa các cost center đúng. Nếu assessment chuyển nhầm sang một cost center trong cùng tập còn lại, tổng vẫn 650. Muốn xác nhận nghiệp vụ phải đọc receiver cụ thể, driver/rule, account 942710 và reference của actual run.

Nếu báo cáo chỉ chọn primary accounts, nó có thể hiển thị CC-SV71 là 150 và phần còn lại 500. Tổng vẫn 650 nhưng không phải số thuần sau assessment 30/620. Vì vậy, grand total đúng không cho phép bỏ qua scope secondary của báo cáo trách nhiệm.

### 7.6. Phép cộng sai tạo ra “chênh lệch” khác

Nếu người dùng cộng tất cả primary CO 900 với secondary debit +120, nhưng bỏ credit −120, kết quả là 1.020.

```text
Phép cộng sai = 900 + 120 = 1.020
Phép tính thuần đúng = 900 + 120 − 120 = 900
```

So 1.020 với toàn FI 1.000 sẽ tạo chênh 20, nhưng 20 là kết quả ròng của **hai phạm vi sai cùng lúc**: đã bỏ FI-only 100 ở bên CO và đã cộng dư secondary debit 120. Không được gọi 20 là một chứng từ thiếu chỉ vì đó là phần chênh cuối.

Khi chuẩn hóa đầy đủ, 900 CO real khớp 900 FI CO-relevant. Mỗi thành phần bridge phải có căn cứ riêng; không tìm một bút toán 20 để hợp thức hóa tổng.

### 7.7. Bằng chứng đủ để kết luận ca chính

Cần đọc account master và quyết định phạm vi FI-only; các journal lines trên ba primary accounts; real account assignments đến cost center/order/WBS; actual assessment lines −120/+120; điều kiện của hai báo cáo và currency/ledger/kỳ.

Kết luận phù hợp:

> Trong phạm vi U710 kỳ 09/N và dữ kiện đã xác nhận, FI CO-relevant 900 khớp CO real 900. Chênh FI tổng 1.000 so với cost center 650 được giải thích đủ bởi FI-only 100, orders 200 và WBS 50. Assessment 120 có tác động thuần 0 trong tập cost centers. Kết luận không tự chứng minh receiver chi tiết hoặc các kỳ khác đều đúng.

## 8. Ca ECC New G/L: tổng cân nhưng functional area chưa khớp

### 8.1. Dữ kiện độc lập

Môi trường giả định E730 dùng ECC với New G/L và real-time integration FI–CO đã được cấu hình để chuyển những luồng cross-functional-area liên quan của ca. Company code 7301, kỳ 10/N, cùng currency, đơn vị **triệu VND**.

Trước allocation, FI và CO đều trình bày tổng chi phí 200:

| Functional area | FI trước | CO trước |
|---|---:|---:|
| FA-ADM – Quản trị | 150 | 150 |
| FA-SAL – Bán hàng | 50 | 50 |
| Tổng | **200** | **200** |

CO đã thực hiện một luồng nội bộ hợp lệ chuyển 50 từ đối tượng thuộc FA-ADM sang đối tượng thuộc FA-SAL. Đây là luồng được xác nhận thuộc phạm vi phải cập nhật FI theo cấu hình của ca. Do kỳ FI bị chặn tại thời điểm xử lý, document liên quan chưa chuyển thành công và đang nằm trong postprocessing worklist. Không có lỗi hay luồng khác.

Sau bước CO nhưng trước xử lý worklist:

| Functional area | FI hiện tại | CO hiện tại | FI − CO |
|---|---:|---:|---:|
| FA-ADM | 150 | 100 | +50 |
| FA-SAL | 50 | 100 | −50 |
| Tổng | **200** | **200** | **0** |

Đây là **sai lệch cập nhật cần xử lý trong dữ kiện của ca**, không chỉ là hai báo cáo chủ động khác phạm vi. Tổng company code bằng nhau không phủ nhận sai lệch theo functional area.

### 8.2. Lần theo cơ chế tích hợp

SAP mô tả real-time integration chuyển các CO documents có liên quan General Ledger sang FI; lỗi như kỳ FI bị khóa hoặc không xác định được account có thể đưa document vào postprocessing worklist. FI documents được tạo trong cơ chế này có thông tin liên hệ tới CO document. [SAP ERP – Real-Time Integration of Controlling with Financial Accounting](https://help.sap.com/docs/SAP_ERP/cc6ef3a3f7414dff94a7e24e677d5637/fdd7d05295f94b4ee10000000a423f68.html?version=6.06.latest).

Quy trình kiểm tra của ca:

1. Xác nhận CO document thực sự đã ghi đúng 50 và hai functional areas.
2. Đọc variant/phạm vi real-time integration để xác nhận luồng thuộc diện chuyển.
3. Tìm document tương ứng trong worklist và đọc lỗi cụ thể.
4. Xác nhận chưa có FI document thành công khác cho cùng luồng; tránh xử lý trùng bằng một bút toán tay.
5. Xử lý nguyên nhân và postprocess qua công cụ được hỗ trợ, theo quy định kỳ kế toán và quyền của tổ chức.
6. Đọc FI document sinh ra, quan hệ tham chiếu và các chiều trước khi đối chiếu lại.

Không tự mở kỳ hoặc đổi ngày ghi sổ chỉ để vượt lỗi. Phương án về kỳ/ngày phải do quy trình kế toán của tổ chức quyết định trong phạm vi được phép. Nếu lỗi account determination, sửa đúng mapping thay vì chọn một account bất kỳ cho cân tổng.

### 8.3. Kết quả phải kiểm sau xử lý

Sau khi luồng được xử lý đúng theo giả định ca:

| Functional area | FI sau | CO sau | Residual |
|---|---:|---:|---:|
| FA-ADM | 100 | 100 | 0 |
| FA-SAL | 100 | 100 | 0 |
| Tổng | **200** | **200** | **0** |

Các dòng tài khoản thực tế phụ thuộc account determination của hệ thống. Bảng chỉ mô tả tác động theo functional area, không phải mẫu nhập FI thủ công.

Không đưa nguyên cơ chế worklist FI–CO này thành giải thích mặc định cho S/4HANA Universal Journal. Nếu một báo cáo S/4HANA khác số, phải xác định đúng mô hình và nguồn trước khi tìm lỗi “CO chờ chuyển FI”.

## 9. Những ca khác biệt có thể giải thích bằng mô hình báo cáo

### 9.1. Extension ledger: dữ liệu vật lý không bằng toàn bộ giá trị báo cáo

Ca độc lập L740: standard ledger 0L có 500 triệu VND chi phí trong phạm vi. Extension ledger Z1 dựa trên 0L có adjustment tăng 30 triệu hợp lệ. Không có adjustment khác.

Báo cáo theo extension ledger cần bao gồm underlying ledger, nên kết quả là 530. Phần delta được lưu trực tiếp ở Z1 chỉ là 30. SAP mô tả extension ledger lưu delta và reporting bao gồm dữ liệu underlying ledger. [SAP – Extension Ledger](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/f2a1f5756fa148c8ae8ec338a2653fad.html).

| Cách đọc trong ca | Giá trị |
|---|---:|
| Báo cáo 0L | 500 |
| Chỉ delta lưu ở Z1 | 30 |
| Báo cáo đúng ngữ nghĩa Z1 trên underlying 0L | 530 |

Không gọi 500 là dữ liệu Z1 bị thiếu nếu một extract chỉ lọc phần delta. Không cộng báo cáo 0L 500 với báo cáo Z1 530 thành chi phí 1.030; hai báo cáo là hai góc nhìn có dữ liệu cơ sở giao nhau.

Nếu FI đang xem Z1 còn CO report đang xem 0L theo giả định, chênh 30 cần được xác định là ledger scope trước khi điều tra mapping tài khoản hoặc integration.

### 9.2. Currency: cùng giao dịch, khác amount

Ca C750 có một expense 1.000 USD, với giá trị lưu company-code currency theo dữ kiện là 25 triệu VND. Một report hiển thị 1.000 ở transaction currency, report kia 25 ở đơn vị triệu VND.

Hai con số không có cùng đơn vị. Cần chọn cùng currency type và đơn vị hoặc lập quy đổi đúng dữ kiện. Không có một residual hợp lệ bằng “25 − 1.000” trong ca này.

Nếu cả hai đều dùng VND nhưng một bên là nghìn, bên kia là triệu, phải chuẩn hóa hệ số hiển thị. Tên currency không đủ để chứng minh amount cùng thang đo.

### 9.3. Document splitting: khác số dòng, không thêm chi phí

Ca V760 có hóa đơn không thuế: expense 60 tại segment S-A, expense 40 tại S-B, phải trả 100. Entry view có thể thể hiện hai dòng expense và một dòng phải trả tổng. General ledger view theo thiết kế splitting của ca tách phải trả thành 60 theo S-A và 40 theo S-B.

| Chỉ tiêu | Entry view của ca | General ledger view của ca |
|---|---:|---:|
| Tổng expense | 100 | 100 |
| Tổng Có phải trả | 100 | 60 + 40 = 100 |
| Số dòng minh họa | 3 | 4 |

Khác số dòng không chứng minh thiếu hoặc trùng chứng từ. SAP mô tả document splitting tạo/chia dòng để phục vụ các chiều báo cáo và cân đối tương ứng. [SAP – Document Splitting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/4911c9cc2a934a18e10000000a42189b.html).

Không cộng entry view và ledger view như hai bộ phát sinh độc lập. Muốn đối chiếu expense CO, chọn các dòng expense thích hợp, không cộng thêm dòng phải trả chỉ vì nó mang segment.

### 9.4. Costing-based CO-PA không phải margin analysis dưới tên khác

Một báo cáo profitability có thể dựa trên accounts hoặc value fields và cơ chế định giá riêng. Margin analysis dùng kiến trúc account-based, còn costing-based CO-PA không tự trở thành cùng một tập P&L line items chỉ vì đang chạy trong S/4HANA.

SAP phân biệt true account assignment tới profitability segment với attributed items phục vụ báo cáo. Khi đối chiếu, cần biết báo cáo đọc loại giá trị nào và có cộng chồng cùng dòng theo nhiều chiều hay không. [SAP – Account Based Profitability Analysis](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361881946.html).

Nếu phạm vi yêu cầu là cost center/order, không mở rộng thành một phép đối chiếu toàn bộ CO-PA mà chưa xác định thước đo. Nếu yêu cầu là đối chiếu profitability với P&L, phải mô tả rõ phương pháp, accounts/value fields, kỳ và quy tắc định giá trước khi lập bridge.

## 10. Quy trình đối chiếu có thể thực hiện trong công việc

### Bước 1 — Viết câu hỏi đối chiếu và tiêu chí đạt

Thay yêu cầu “FI với CO phải khớp” bằng một câu có phạm vi:

> Đối chiếu expense actual liên quan CO của company code 7101, kỳ 09/N, ledger 0L, VND với real costs của toàn bộ cost center, order và WBS trong cùng phạm vi; giải thích các dòng FI-only và luồng nội bộ trước khi kết luận residual.

Nếu yêu cầu là theo functional area, thêm chiều đó vào tiêu chí. Nếu chỉ kiểm total thì không báo đã xác minh mọi chiều quản trị.

Tiêu chí đạt có thể là residual 0 sau các điều chỉnh phạm vi có căn cứ. Nếu có ngưỡng làm tròn được tổ chức duyệt, ghi chính xác ngưỡng, currency và lý do. Không tự đặt tolerance theo tỷ lệ phần trăm để che một chứng từ thiếu.

### Bước 2 — Chụp điều kiện chọn của hai bên

Ghi báo cáo/ứng dụng, variant và các khóa ở mục 4. Kiểm tra cả bộ lọc ẩn, subtotal, account hierarchy và quyền người dùng. Hai người có thể mở cùng report nhưng thấy khác nhau vì quyền tổ chức hoặc variant cá nhân.

Nếu tài khoản dùng group/interval, mở rộng ra danh sách thực tế. Tên “toàn bộ chi phí” không chứng minh đủ account; một nhóm cũ có thể thiếu secondary account mới. Cũng không tự mở rộng mọi group nguồn allocation chỉ để báo cáo có số.

### Bước 3 — Chọn cùng thời điểm và loại dữ liệu

Đối chiếu dữ liệu tại một cutoff rõ. Nếu posting vẫn tiếp tục trong lúc lấy hai báo cáo, ghi lại các chứng từ phát sinh giữa hai thời điểm hoặc lấy lại theo cùng cutoff.

Tách actual khỏi parked document, simulation, test run, plan, commitment và statistical values theo chức năng. Một purchase commitment chưa thành expense actual không được thêm vào CO actual để so với FI expense. Một test run settlement không chứng minh FI-AA đã được ghi nhận.

### Bước 4 — Chuẩn hóa amount và dấu

Chọn cùng currency type, currency code, đơn vị hiển thị và quy ước dấu. Nếu FI báo expense dương còn report CO trình bày credit sender bằng ký hiệu Có riêng, cần chuyển về cùng phép tính thuần.

Không dùng absolute value cho mọi dòng khi mục tiêu là net cost. Ví dụ +100, −80, +80 có tổng thuần 100 nhưng tổng trị tuyệt đối 260. 260 có thể là chỉ tiêu phân tích mức luân chuyển nếu được định nghĩa riêng; nó không phải expense thuần của phạm vi.

### Bước 5 — So tổng ở cùng phạm vi rồi tách theo chiều

Bắt đầu từ total để xác nhận quy mô chênh lệch, sau đó chia theo company code, account, period, real object và các chiều yêu cầu. Không đi thẳng vào từng chứng từ khi tổng khác chỉ vì đã chọn sai currency; cũng không dừng ở total khi yêu cầu là khớp functional area.

Một bảng phân tích nên có:

| Khóa phân tích | FI chuẩn hóa | CO chuẩn hóa | FI − CO | Loại giải thích | Bằng chứng |
|---|---:|---:|---:|---|---|
| Account hoặc nhóm nguồn | | | | Phạm vi/loại dữ liệu/cập nhật/chưa rõ | Reference cụ thể |
| Real object hoặc chiều trách nhiệm | | | | Theo cùng định nghĩa | Line item/report |
| Phần ngoài scope | | | | Điều chỉnh bridge | Master/quyết định thiết kế |
| Residual cuối | | | | Chưa được phép gán nguyên nhân nếu thiếu bằng chứng | Danh sách việc cần đọc |

### Bước 6 — Lập bridge bằng các phần không đếm chồng

Mỗi khoản điều chỉnh bridge phải có dấu, giá trị, khóa và bằng chứng. Các bucket phải tránh chồng lặp.

Ví dụ, một khoản 30 trên order đồng thời thuộc account FI-only không thể vừa bị trừ ở bucket FI-only vừa bị trừ lần nữa ở bucket orders nếu bridge đã loại nó khỏi tập trước. Cần quyết định thứ tự hoặc quy tắc phân loại rõ ràng, rồi đánh dấu những dòng đã thuộc bucket nào.

Không dùng “khác do mô hình” như một bucket gom mọi residual chưa biết. Câu giải thích đó phải chỉ ra khác biệt cụ thể: giá trị nào, account/object nào, loại view nào, loại giá trị nào và cách quy về cùng phạm vi.

### Bước 7 — Truy phần chưa rõ đến chứng từ hoặc lần cập nhật

Với từng residual còn lại, đọc dòng và reference. Các câu hỏi hữu ích:

1. Dòng nguồn đã posted, parked, reversed hay chỉ simulated?
2. Chứng từ thuộc đúng company code, năm tài chính và kỳ không?
3. Account được dùng có chức năng CO theo thiết kế chưa?
4. Real account assignment là gì; có đang nằm ngoài report object group không?
5. Có dòng allocation/settlement/correction làm thay đổi net cost không?
6. Trong ECC, luồng có phải chuyển qua cơ chế tích hợp tương ứng và có lỗi cập nhật không?
7. Nếu đang xem hệ thống nhận bản sao, source reference đã được tải/mapped đúng chưa?
8. Có phải join/extract đang nhân amount hoặc bỏ các dòng không có ở một view không?

Không tìm một chứng từ có số tiền bằng residual rồi kết luận đó là nguyên nhân. Cần chứng minh nó bị chọn/loại sai hoặc cập nhật sai trong chính phép đối chiếu.

### Bước 8 — Xác định lớp sửa và kiểm lại đúng phần bị ảnh hưởng

| Nguyên nhân được chứng minh | Lớp cần xử lý | Phép kiểm sau xử lý |
|---|---|---|
| Sai bộ lọc/currency/ledger | Report variant hoặc cách lấy dữ liệu | Hai báo cáo cùng phạm vi, bridge không còn khoản đó |
| Thiếu account trong nhóm báo cáo | Nhóm/variant đúng mục đích | Dòng đã có được hiển thị, không phát sinh posting mới |
| Sai real account assignment | Nghiệp vụ nguồn hoặc correction được hỗ trợ | Đối tượng đúng, reference và net amount đúng |
| Account master không đúng thiết kế | Quy trình thay đổi master và phụ thuộc | Giao dịch thử đúng, lịch sử được đánh giá riêng |
| ECC integration document bị lỗi | Nguyên nhân và postprocessing chính thức | FI/CO liên hệ được, chiều chịu ảnh hưởng khớp |
| Sai mapping/extract/refresh ngoài nguồn | Pipeline hoặc mô hình dữ liệu báo cáo | Tập dòng/count/amount sau tải, đúng cutoff |
| Sai nghiệp vụ allocation/settlement | Rule, nguồn, run và correction tương ứng | Đúng sender/receiver/account/amount, không chỉ tổng |
| Bằng chứng về bất nhất kỹ thuật sau khi loại các nguyên nhân khác | Công cụ kiểm tra chuẩn và nhóm phụ trách hệ thống | Kết quả điều tra được ghi rõ; không sửa bảng trực tiếp |

Sau correction, đối chiếu lại phạm vi tác động và các chiều liên quan. Không cần chạy lại toàn bộ quy trình cuối kỳ nếu chỉ sửa một variant đọc báo cáo. Ngược lại, nếu sửa dòng nguồn đã được allocation hoặc settlement, cần đánh giá bước downstream trước khi kết luận.

## 11. Phân biệt ba mức kết luận

### 11.1. Chênh lệch được giải thích bởi phạm vi

Đây là trường hợp như ca chính: FI total khác cost center total nhưng bridge chứng minh các khoản ngoài scope và residual bằng 0. Có thể không cần ghi thêm chứng từ nào.

Kết luận nên nêu khoản khác biệt và mục đích báo cáo. Không gọi một báo cáo “sai” chỉ vì nó cố ý đo phạm vi hẹp hơn; chỉ coi sai khi người dùng dùng nó để trả lời một câu hỏi mà nó không bao quát.

### 11.2. Sai điều kiện hoặc mô hình báo cáo

Report có thể chọn sai ledger, account group, currency hoặc cộng real với statistical. Extract có thể bỏ underlying ledger hoặc nhân dòng do join không đúng cardinality. Dữ liệu nguồn vẫn có thể đúng.

Cần sửa report/model và kiểm bằng một mẫu có nguồn rõ. Không “sửa” SAP posting để bù một lỗi cộng trùng ngoài hệ thống. Nếu dữ liệu báo cáo đã được dùng cho quyết định nghiệp vụ, cần ghi phạm vi và phiên bản kết quả đã sửa theo quy trình nội bộ.

### 11.3. Sai nghiệp vụ hoặc cập nhật thực sự

Ví dụ ca ECC E730 có document thuộc diện chuyển nhưng còn trong worklist. Một ví dụ khác là chi phí được gán sai real object so với chứng từ nghiệp vụ đã được duyệt. Những trường hợp này cần xử lý tại lớp nguồn/tích hợp/correction phù hợp.

Không mặc định S/4HANA không thể có lỗi nghiệp vụ vì có Universal Journal. Kiến trúc chung đảm bảo các chiều actual trong cùng dòng được dùng nhất quán; nó không quyết định thay con người rằng account, cost center hoặc rule được chọn đã đúng mục đích kinh doanh.

Nếu sau khi chuẩn hóa đầy đủ vẫn có dấu hiệu bất nhất không giải thích được, lưu bằng chứng và dùng công cụ chuẩn để điều tra. Không sửa ACDOCA, BSEG, COEP hoặc các bảng liên quan trực tiếp để ép khớp.

## 12. Kiểm soát khi trích xuất hoặc làm việc với nhóm kỹ thuật

### 12.1. Đưa yêu cầu theo ngữ nghĩa trước tên bảng

Một yêu cầu tốt là:

> Cần tập actual real expense của ledger và company code đã chỉ định, bao gồm debit/credit nội bộ theo kỳ, tách statistical values; giữ khóa source reference để truy đến journal entry và real object. Extension ledger phải được đọc theo ngữ nghĩa underlying + delta nếu thuộc phạm vi.

Sau đó mới xác định app, CDS view, API hoặc bảng phù hợp theo release và quyền truy cập. Không yêu cầu “lấy toàn COEP và BSEG rồi join” khi chưa biết mô hình S/4HANA và nguồn thực của báo cáo.

Đối với môi trường Cloud hoặc extensibility có giới hạn, ưu tiên nguồn dữ liệu được phát hành/hỗ trợ. Không coi quyền không đọc trực tiếp bảng là thiếu dữ liệu nghiệp vụ.

### 12.2. Ba kiểu nhân dòng thường gặp

**Join chỉ theo document number.** Số chứng từ cần các thành phần khóa liên quan như company code/năm và ngữ cảnh ledger; không dùng số riêng lẻ như mã duy nhất toàn hệ thống.

**Join hai tập line items qua header mà không ghép đúng mức chi tiết.** Nếu một chứng từ có 3 dòng trong tập A và 4 dòng trong tập B, join kiểu tất cả với tất cả có thể tạo 12 dòng. Cộng amount sau join sẽ nhân số dù dữ liệu nguồn không trùng.

**Gộp cùng dữ liệu từ hai nguồn góc nhìn.** Một extract lấy cả entry view và ledger view rồi cộng như phát sinh độc lập có thể đếm cùng nghiệp vụ hai lần. Tương tự, cộng một báo cáo extension ledger đã gồm underlying với underlying report sẽ đếm chồng.

Các con số 3×4 chỉ minh họa cardinality, không phải cấu trúc cố định của một SAP document. Kiểm count và amount trước/sau join, cùng khóa nguồn, là bước quan trọng để xác nhận mô hình report.

### 12.3. Không lấy số dòng làm tiêu chí duy nhất

Số dòng khác nhau có thể do splitting, aggregation hoặc cách view phản ánh dữ liệu. Count có ích để phát hiện thay đổi bất thường, nhưng phải đọc amount và khóa cùng ngữ nghĩa. Không yêu cầu BSEG và ACDOCA có count bằng nhau cho mọi loại giao dịch.

Một phép đối chiếu extraction hữu ích nên có ba mức:

1. Tổng amount theo scope và đơn vị đã chuẩn hóa.
2. Phân tích account/object/ledger/kỳ có liên quan.
3. Mẫu source reference đi từ báo cáo về dòng chứng từ.

Nếu cả ba mức chưa nhất quán, không đánh dấu pipeline đạt chỉ vì grand total tình cờ khớp.

## 13. Những lỗi xử lý cần tránh

| Cách làm | Vì sao gây vấn đề | Cách làm có căn cứ |
|---|---|---|
| Tạo bút toán FI bằng residual trước khi truy nguồn | Có thể tăng/giảm chi phí vốn đúng và tạo chênh lệch thật | Chuẩn hóa scope và bridge trước |
| Đổi mọi expense account sang CO-relevant | Bỏ qua thiết kế FI-only và phụ thuộc | Xác nhận yêu cầu nghiệp vụ, master và phạm vi thay đổi |
| Gán một cost center chung cho mọi khoản thiếu | Làm tổng có vẻ đủ nhưng sai trách nhiệm | Sửa nguồn dẫn xuất/real object đúng |
| Cộng real với statistical | Đếm một chi phí kinh tế nhiều lần | Tách loại giá trị và vai trò object |
| Chỉ lấy secondary debit | Bỏ credit sender trong net cost | Bao quát luồng có dấu và scope rõ |
| Dùng transaction currency so với local currency | Khác đơn vị nên residual vô nghĩa | Chọn cùng currency type và thang đo |
| Tìm lỗi giao diện ECC trong S/4HANA theo thói quen | Bỏ qua Universal Journal và report semantics | Xác nhận mô hình trước khi chẩn đoán |
| Cho rằng S/4HANA khiến mọi report phải giống nhau | Bỏ qua phạm vi/ledger/statistical/plan và quyền | So cùng thước đo và tập dòng |
| Chỉnh date để report tháng này có số | Làm sai kỳ nghiệp vụ | Sửa điều kiện chọn hoặc quy trình kế toán đúng |
| Chạy allocation/settlement lại vì report trống | Có thể tác động dữ liệu khi lỗi chỉ ở bộ lọc | Đọc status, reference và cơ chế rerun trước |
| Sửa bảng trực tiếp | Phá nhất quán và dấu vết của hệ thống | Dùng chức năng chuẩn và quy trình correction |
| Gom mọi chênh vào “do mô hình” | Không có bằng chứng để nghiệm thu | Mỗi bucket có dòng, scope và lý do cụ thể |

## 14. Hồ sơ bàn giao một kết quả đối chiếu

Một người không tham gia phân tích phải đọc được hồ sơ và tái hiện phép đối chiếu. Bộ tối thiểu gồm:

- Câu hỏi đối chiếu và tiêu chí đạt.
- Nền tảng/release, môi trường và phạm vi tổ chức.
- Hai báo cáo hoặc nguồn dữ liệu cùng variant/bộ lọc, cutoff, ledger, currency và loại giá trị.
- Danh sách account/object scope đã mở rộng đủ để giải thích.
- Tổng ban đầu, bridge theo các bucket không đếm chồng và residual cuối.
- Reference của các chứng từ hoặc run dùng để chứng minh từng bucket quan trọng.
- Loại kết luận: khác phạm vi, lỗi báo cáo, lỗi nghiệp vụ/cập nhật hay còn thiếu bằng chứng.
- Những correction đã thực hiện và kết quả đọc lại theo phạm vi tác động.
- Phần chưa kiểm tra, quyền còn thiếu hoặc các kỳ/đối tượng không được suy rộng.

Một bản bridge có số residual 0 nhưng thiếu căn cứ phân loại chưa phải kết quả đủ để nghiệm thu. Một bản ghi “còn 15 chưa rõ, đã xác định nằm ở account X và tập 3 source references” hữu ích hơn một kết luận “đã khớp trong tolerance” không nêu tolerance được duyệt ở đâu.

Không công bố “FI–CO hoàn toàn khớp” từ một mẫu duy nhất. Có thể kết luận phạm vi đã kiểm tra đạt; các hệ thống/kỳ/valuation khác cần bằng chứng riêng nếu thuộc yêu cầu.

## 15. Bài tập thực hành

Các bài tập dưới đây **độc lập với nhau và với các ca trước**. Đơn vị tiền được nêu riêng; không cộng các dữ kiện giữa bài. Tự giải trước khi xem phần 16.

### Bài 1 — Nhận định về mô hình

Đánh dấu đúng hoặc sai và giải thích ngắn:

1. Trong S/4HANA, hai report có nhãn FI và CO khác số luôn chứng minh có hai bản actual chưa đồng bộ.
2. Classic G/L và New G/L trong ECC luôn dùng cùng một quy trình reconciliation postings.
3. Một báo cáo chỉ chọn cost center bao quát mọi real cost trên order và WBS.
4. Universal Journal làm việc kiểm tra đúng account và real object không còn cần thiết.
5. BSEG vẫn tồn tại trên S/4HANA, nhưng không phải mọi ACDOCA line đều phải có một BSEG line đổi một dòng.
6. Statistical cost ở một statistical order có thể dùng để theo dõi cùng khoản thực ở cost center.
7. Nếu total company code khớp thì functional area chắc chắn cũng khớp.
8. Phải biết actual/plan, ledger, currency và scope trước khi tính residual có ý nghĩa.

### Bài 2 — Bridge từ FI đến cost center

Ca U801 thuộc S/4HANA, company code 8011, cùng actual kỳ, ledger và VND; mọi giá trị bằng **triệu VND**. Không có thuế, tỷ giá, statistical, allocation, capitalization hoặc luồng khác.

- FI expense tổng 760.
- 60 thuộc account FI-only đã được duyệt.
- Phần liên quan CO được gán thực: cost centers 500, internal orders 150, WBS 50.
- Hai report dùng cùng cutoff và cùng cách lấy amount.

Hãy giải thích chênh lệch FI tổng so với cost center, lập bridge và tính residual khi mở rộng CO đến toàn bộ real objects của ca. Có cần một FI adjustment 260 để “bổ sung CO” không?

### Bài 3 — Đối tượng thống kê

Ca ST802 có hóa đơn expense 75 triệu VND. Dữ kiện xác nhận real cost nằm ở CC-ST82; một statistical order SO-ST82 đồng thời theo dõi toàn bộ 75. Không có nghiệp vụ khác.

Người dùng gộp báo cáo cost center 75 với order 75 và kết luận CO là 150, FI chỉ có 75 nên thiếu 75 ở FI. Hãy xác định tổng kinh tế đúng và nêu thông tin phải giữ khi tạo report gộp.

### Bài 4 — Secondary debit/credit và phạm vi

Ca A803 có primary source 180 triệu VND tại sender CC-S. Assessment hợp lệ chuyển 120 sang hai receiver R1 và R2 theo tỷ lệ 3:1, tất cả cùng company code/kỳ/currency và cùng phạm vi báo cáo. Không có chi phí khác.

Tính số dư thuần sender, R1, R2 và toàn phạm vi. Nếu report CO cộng primary 180 với secondary debit 120 nhưng bỏ credit sender, nó cho số nào và đã cộng dư bao nhiêu? Report chỉ chọn receiver có 120 có được dùng làm expense mua ngoài mới của công ty không?

### Bài 5 — ECC: total đúng nhưng chiều sai

Ca E804 dùng ECC New G/L với real-time integration. Luồng của ca thuộc phạm vi phải chuyển FI. Đơn vị **triệu VND**.

Trước một CO allocation, FI và CO cùng có FA-A 90, FA-B 110. CO đã chuyển 30 từ A sang B. FI document tương ứng chưa được tạo thành công và có lỗi trong worklist. Không có luồng khác.

Tính bảng FI/CO và residual theo từng functional area. Grand total có khớp không? Nêu trình tự kiểm tra trước khi postprocess và lý do không nhập ngay một bút toán FI thủ công 30.

### Bài 6 — Extension ledger và cộng chồng

Ca L805 có standard ledger 0L ghi expense 900 triệu VND. Extension ledger ZX dựa trên 0L chỉ có delta tăng expense 45; không có delta khác và cùng phạm vi còn lại.

Hãy tính báo cáo 0L, dữ liệu delta ZX và báo cáo ZX theo đúng ngữ nghĩa. Một extract chỉ lấy phần vật lý ZX cho 45 có thiếu 900 do “CO chưa cập nhật” không? Một người cộng báo cáo 0L và báo cáo ZX thành 1.845 đã đếm chồng phần nào?

### Bài 7 — Khác thời gian, tiền tệ và số dòng

Ba tình huống độc lập:

1. FI chọn posting date tháng 11/N. Một chứng từ 20 triệu VND có posting date 30/11/N, entry date 02/12/N. Extract CO chọn entry date trong tháng 11. Giả định account/object hợp lệ, không có lỗi cập nhật. Nguyên nhân trực tiếp cần kiểm là gì?
2. FI hiển thị 50 theo đơn vị triệu VND; report khác hiển thị 50.000 theo đơn vị nghìn VND cho cùng khoản. Hai số có khác giá trị kinh tế không?
3. Entry view có expense 70 và 30 cùng phải trả 100; ledger view split phải trả thành 70 và 30 theo hai segment. Có cần expense correction vì số dòng khác không?

Với mỗi tình huống, nêu việc phải chuẩn hóa trước khi truy lỗi integration.

### Bài 8 — Bridge có các bucket đếm chồng

Ca U806 có FI expense 1.200 triệu VND. Tập FI-only là 100. Phần liên quan CO còn lại được gán real theo dữ kiện:

- Cost centers 800.
- Internal orders 200.
- WBS 100.

Một bảng bridge trừ FI-only 100, trừ orders 200, trừ WBS 100, rồi trừ thêm 40 “account ngoài nhóm báo cáo”. Sau đó đưa ra expected cost center 760. Kiểm tra dòng cho biết 40 đó đã nằm hoàn toàn trong 200 real orders được trừ ở bước trước; không có dòng cost center bị loại bởi nhóm. Report cost center thực tế là 800.

Hãy tính bridge đúng, chỉ ra lỗi 40 và residual sau chuẩn hóa. Vì sao không được ghi một correction −40 vào cost center để làm theo bridge 760?

## 16. Đáp án để tự đối chiếu

### Đáp án bài 1

1. **Sai.** S/4HANA dùng chung dòng actual trong phạm vi Universal Journal. Trước hết phải kiểm phạm vi report, ledger, currency, loại giá trị, object và nguồn trích xuất.
2. **Sai.** Trong mô hình ECC được mô tả, New G/L có real-time integration thay thế reconciliation postings từ reconciliation ledger; trạng thái cấu hình/reporting cụ thể phải được xác nhận.
3. **Sai.** Cost center chỉ là một loại đối tượng. Chi phí thực có thể nằm trên order/WBS hoặc đối tượng khác phù hợp quy trình.
4. **Sai.** Dữ liệu chung không bảo đảm account assignment hoặc quyết định nghiệp vụ do người dùng/cấu hình chọn đã đúng.
5. **Đúng.** Phải hiểu view, loại giao dịch, ledger, splitting và vai trò nguồn; không yêu cầu count hoặc từng dòng tương ứng máy móc.
6. **Đúng.** Không cộng real và statistical như hai khoản chi phí kinh tế khác nhau.
7. **Sai.** Hai chiều có thể lệch +30/−30 trong khi tổng ròng bằng 0.
8. **Đúng.** Nếu hai số chưa cùng thước đo và đơn vị, residual chưa có nghĩa kiểm soát.

### Đáp án bài 2

| Bước | Giá trị còn lại |
|---|---:|
| FI expense tổng | 760 |
| Loại FI-only 60 | 700 |
| Loại orders 150 do report đích chỉ chọn cost center | 550 |
| Loại WBS 50 | **500** |

Chênh FI tổng 760 so với cost center 500 là 260, gồm 60 + 150 + 50. Không có bằng chứng CO thiếu cập nhật.

Nếu mở rộng CO real:

```text
CO real = 500 + 150 + 50 = 700
FI CO-relevant = 760 − 60 = 700
Residual = 700 − 700 = 0
```

Không tạo FI adjustment 260. Adjustment không sửa phạm vi report; nó sẽ làm thay đổi số liệu nguồn đang được giải thích đầy đủ.

### Đáp án bài 3

Tổng chi phí kinh tế là 75 triệu VND. CC-ST82 mang 75 real; SO-ST82 theo dõi 75 statistical của cùng khoản. Phép cộng 150 đã đếm cùng chi phí hai lần.

Report gộp cần giữ loại đối tượng, vai trò real/statistical, loại giá trị và khóa nguồn đủ truy nguyên. Có thể trình bày hai góc nhìn song song nhưng không cộng statistical vào real total mà không nêu một thước đo khác rõ ràng. Không bổ sung FI expense 75 để theo một phép cộng sai.

### Đáp án bài 4

```text
R1 nhận = 120 × 3/4 = 90
R2 nhận = 120 × 1/4 = 30
Sender còn = 180 − 120 = 60
Tổng thuần = 60 + 90 + 30 = 180
```

Report sai cho 180 + 120 = 300, cộng dư 120 vì bỏ secondary credit −120 ở sender. Tính đủ các dòng sẽ là 180 − 120 + 120 = 180.

Receiver-only 120 là chi phí nhận trong phạm vi hai receiver. Không gọi đó là expense mua ngoài mới; nguồn 180 đã được ghi nhận từ trước. Nếu muốn phân tích tổng công ty cần đúng scope account và các dòng đối ứng.

### Đáp án bài 5

Sau CO allocation nhưng trước xử lý worklist:

| Functional area | FI | CO | FI − CO |
|---|---:|---:|---:|
| FA-A | 90 | 60 | +30 |
| FA-B | 110 | 140 | −30 |
| Tổng | **200** | **200** | **0** |

Total khớp nhưng các chiều không khớp. Cần đọc CO document, xác nhận luồng thuộc phạm vi integration, xem worklist và lỗi cụ thể, kiểm chưa có FI document thành công khác, rồi xử lý nguyên nhân qua quy trình được phép trước postprocessing.

Không nhập tay ngay 30 vì có thể tạo trùng khi document chính thức được xử lý và bỏ liên kết nghiệp vụ. Các account/dimensions cần theo account determination và công cụ chuẩn. Sau xử lý, FI phải đạt A 60/B 140 như CO trong dữ kiện này; cần kiểm cả reference và residual từng chiều.

### Đáp án bài 6

| Cách nhìn | Giá trị |
|---|---:|
| Report 0L | 900 |
| Delta trực tiếp ZX | 45 |
| Report ZX trên underlying 0L | **945** |

45 không phải toàn bộ giá trị reporting ZX. Extract chỉ lấy delta chưa tái hiện đúng ngữ nghĩa extension ledger; không đủ cơ sở nói CO thiếu cập nhật 900.

Cộng report 0L 900 với report ZX 945 thành 1.845 đã đếm lại underlying 900. Hai report là hai view có phần nguồn giao nhau. Cần chọn ledger view cần phân tích hoặc so riêng delta 45, không cộng các view như các phát sinh độc lập.

### Đáp án bài 7

1. Hai bên dùng khác loại ngày. Chứng từ thuộc tháng 11 theo posting date nhưng ngoài tập entry date tháng 11. Cần cùng điều kiện thời gian/cutoff trước khi gọi là lỗi integration. Không đổi posting date đúng sang tháng 12 để khớp extract.
2. 50 triệu VND bằng 50.000 nghìn VND. Cần chuẩn hóa đơn vị hiển thị; không có chênh lệch kinh tế trong dữ kiện.
3. Expense vẫn 100, phải trả vẫn 100. Ledger view chia phải trả theo segment không tạo expense mới. Cần chọn cùng view/mức chi tiết và đúng tập expense; không tạo correction chỉ vì count khác.

Nếu sau chuẩn hóa còn residual, mới truy dòng và nguồn cập nhật theo mô hình đã xác định.

### Đáp án bài 8

Bridge đúng là:

```text
FI expense tổng           = 1.200
Loại FI-only              = −100
FI CO-relevant            = 1.100
Loại real orders khỏi scope cost center = −200
Loại WBS khỏi scope cost center         = −100
Expected cost center      = 800
Report cost center        = 800
Residual                  = 0
```

40 đã nằm trong 200 orders nên không được trừ lần nữa. Bucket “account ngoài nhóm” của bridge này đếm chồng những dòng đã loại. Theo dữ kiện không có 40 cost center bị report bỏ sót.

Correction −40 sẽ làm dữ liệu chi phí thật giảm sai chỉ để đi theo phép bridge sai. Cần sửa cách phân loại bridge, giữ trace các dòng thuộc từng bucket và kiểm chúng không giao nhau ngoài quy tắc đã công bố.

## 17. Các câu hỏi cuối cùng trước khi kết luận

Một kết quả đối chiếu có căn cứ phải trả lời được:

1. Đây là mô hình classic G/L, New G/L, Universal Journal hay dữ liệu trích xuất ngoài nguồn?
2. Hai số đã cùng company code, kỳ/cutoff, ledger, currency, loại giá trị và account scope chưa?
3. Đã bao quát các real objects phù hợp và tách statistical values chưa?
4. Luồng primary/secondary đang được tính gross hay net; credit sender có bị bỏ không?
5. Entry view, ledger view hoặc extension ledger có đang được hiểu đúng không?
6. Mỗi khoản bridge có nguồn, dấu và phạm vi rõ; các bucket có đếm chồng không?
7. Residual còn lại đã được truy tới dòng hoặc cơ chế cập nhật cụ thể chưa?
8. Kết luận đang xác minh scope báo cáo, nghiệp vụ thực tế hay cả hai; phần nào còn thiếu bằng chứng?

Mô hình dữ liệu quyết định cách giải thích khác biệt, còn chứng từ và điều kiện chọn quyết định tính đúng của từng phép so. Khi cùng phạm vi đã được xác lập, người thực hiện mới có thể kết luận khoản nào là khác biệt hợp lệ, khoản nào là lỗi báo cáo và khoản nào cần correction trong hệ thống.
