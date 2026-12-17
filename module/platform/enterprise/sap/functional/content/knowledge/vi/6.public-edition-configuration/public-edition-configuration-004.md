# Từ yêu cầu nghiệp vụ đến lựa chọn quốc gia, quy trình trong phạm vi và điều kiện phụ thuộc

Một yêu cầu như “triển khai mua hàng, sản xuất và bán hàng cho hai nước” chưa đủ để chọn scope trong SAP S/4HANA Cloud Public Edition. Cần biết đơn vị nào thực hiện từng quy trình, giao dịch kết thúc ở đâu, những biến thể nào cần dùng và điều kiện nào phải có trước.

Vai trò của SAP functional là chuyển nhu cầu thành một bộ lựa chọn có thể giải thích: **quốc gia/vùng nào, quy trình nào cho từng quốc gia/vùng, phụ thuộc nào và bằng chứng nào xác nhận đáp ứng**. Bộ lựa chọn này sẽ chi phối nội dung được cung cấp, hoạt động cấu hình, dữ liệu cần chuẩn bị và các ca kiểm thử liên phân hệ.

Bài học sử dụng SAP Central Business Configuration, viết tắt CBC, trong môi trường Public Edition được xác nhận là sử dụng công cụ này. Các quốc gia A/B, nhãn quy trình và số liệu là giả định học tập, không phải mã scope item hoặc tuyên bố khả dụng cho một quốc gia thật. Tên/ID cùng phạm vi khả dụng phải lấy từ catalog và tài liệu đúng phiên bản của môi trường.

## 1. Lựa chọn scope là quyết định nghiệp vụ có điều kiện

Trong CBC, scope được xây dựng từ quốc gia/vùng và các scenario hoặc bundle được cung cấp. Scenario có nội dung định trước cho một quy trình; bundle nhóm các scenario theo phạm vi tương ứng. Công cụ tính ra các hoạt động cấu hình liên quan đến lựa chọn, nhưng không tự biết mọi chính sách và ngoại lệ riêng của doanh nghiệp. [Nguồn: SAP Central Business Configuration — Scoping](https://help.sap.com/doc/c38e987da8cf471f8888d703938f2ef1/SHIP3.0/en-US/SAPCentralBusinessConfiguration_ProjectExperience_en-US.pdf).

Cần phân biệt:

| Thành phần | Câu hỏi |
|---|---|
| Yêu cầu kinh doanh | Doanh nghiệp cần xử lý sự kiện nào và đạt kết quả gì? |
| Quy trình ứng viên | Nội dung chuẩn nào có thể đáp ứng các bước và biến thể đó? |
| Lựa chọn quốc gia | Nội dung cần áp dụng cho đơn vị vận hành/kế toán ở đâu? |
| Lựa chọn scope | Scenario/bundle nào được đưa vào workspace và áp dụng cho quốc gia nào? |
| Phụ thuộc | Nội dung, quyết định, dữ liệu hoặc hệ thống nào phải có cùng? |
| Cấu hình chi tiết | Giá trị nào điều chỉnh hành vi trong phạm vi được cung cấp? |
| Kiểm chứng | Chứng từ, trạng thái, lượng và giá trị nào chứng minh nhu cầu được đáp ứng? |

Chọn một scenario không tương đương đã hoàn tất cấu hình, dữ liệu chủ, tích hợp và kiểm thử. Không có một dấu chọn nào thay cho toàn bộ chuỗi công việc đó.

## 2. Mô tả yêu cầu trước khi tìm tên scenario

Dùng cấu trúc sau cho từng yêu cầu:

```text
Mã yêu cầu và người sở hữu:
Đơn vị/phạm vi tổ chức và quốc gia liên quan:
Sự kiện bắt đầu:
Đầu vào, dữ liệu chủ và điều kiện trước:
Các bước chính:
Biến thể/ngoại lệ bắt buộc:
Kết quả cuối và bằng chứng:
Giao tiếp với hệ thống khác:
Thời điểm triển khai và phần ngoài phạm vi:
```

Ví dụ “mua nguyên liệu” cần làm rõ mua nhập kho hay mua tiêu dùng trực tiếp, nhận hàng một phần có được phép không, có hóa đơn trước nhận không, có trả nhà cung cấp, dịch vụ, thuê ngoài hoặc giao dịch liên công ty không.

Các biến thể có thể dẫn đến scenario hoặc cấu hình khác. Nếu chưa làm rõ, functional có thể chọn một quy trình đủ tên “mua hàng” nhưng thiếu chính nhánh người dùng cần.

### 2.1. Viết kết quả theo ý nghĩa, không theo mã màn hình cũ

Một yêu cầu từ hệ thống cũ có thể nói “giữ giao dịch X”. Hãy diễn đạt lại thành hành vi:

> Người dùng cần ghi nhận một lần nhận hàng một phần, giữ đúng lượng còn mở của đơn mua và đối chiếu được giá trị nhận với hóa đơn cùng công nợ.

Cách viết này cho phép đối chiếu với quy trình chuẩn Public Edition mà không buộc phương án đích sao chép đúng màn hình cũ.

### 2.2. Tách điều kiện bắt buộc và mong muốn

Ghi rõ những gì phải có để vận hành giai đoạn đầu, những gì có thể thực hiện ở giai đoạn sau và phần chỉ là mong muốn khảo sát. Khi một nhánh bắt buộc chưa được đáp ứng, nó không được biến thành “ngoài phạm vi” chỉ để khớp catalog.

Ngược lại, không chọn hàng loạt quy trình tương lai chưa có quyết định chỉ vì nhìn thấy trong công cụ. Mỗi lựa chọn cần lý do cùng trách nhiệm triển khai.

## 3. Xác định quốc gia/vùng từ đơn vị sử dụng

Quốc gia scope cần được nối với các đơn vị và quy trình sẽ dùng nội dung. Không chọn chỉ từ ngôn ngữ người dùng, quốc tịch nhà cung cấp hoặc nơi khách hàng nhận hàng.

Ví dụ, doanh nghiệp tại nước A mua hàng từ nhà cung cấp ở nước C. Chỉ riêng việc nhà cung cấp ở C chưa chứng minh phải kích hoạt toàn bộ nội dung cho một đơn vị kinh doanh tại C. Cần xem doanh nghiệp có đơn vị/phạm vi vận hành tương ứng tại C không và quy trình xuyên biên giới được hỗ trợ bằng nội dung nào.

| Dữ kiện | Cần hỏi thêm trước lựa chọn |
|---|---|
| Có pháp nhân/đơn vị kế toán ở nước B | Quy trình và bản địa hóa nào cần cho B trong release áp dụng? |
| Có kho hoặc plant ở nước khác | Quan hệ tổ chức, sở hữu và loại quy trình có phù hợp thiết kế không? |
| Có khách hàng nước ngoài | Đây là bán từ đơn vị hiện tại hay vận hành thêm đơn vị tại nước đó? |
| Có người dùng nói ngôn ngữ khác | Cần ngôn ngữ hiển thị nào; có làm phát sinh quốc gia scope không? |
| Có yêu cầu báo cáo tập đoàn | Cần quyết định ledger, tiền tệ, dữ liệu và quy trình tài chính nào? |

Thông tin về yêu cầu địa phương phải do người có trách nhiệm nghiệp vụ xác nhận. Việc một country có trong catalog không chứng minh mọi yêu cầu tài chính hoặc báo cáo riêng của doanh nghiệp đã được bao phủ.

### 3.1. Quốc gia và ngôn ngữ là hai lựa chọn khác nhau

Ngôn ngữ giúp người dùng đọc mô tả/giao diện theo khả năng được cung cấp. Nó không thay bản địa hóa hoặc phạm vi quy trình của quốc gia.

Khi chọn ngôn ngữ, kiểm tra quy tắc của landscape và release. Không giả định mọi mô tả tùy chỉnh đều tự có bản dịch hoặc việc thêm ngôn ngữ sẽ tạo nội dung quốc gia còn thiếu.

### 3.2. Cùng bundle có thể khác nội dung theo nước

CBC cung cấp scoping theo country/region; tập scenario trong một bundle có thể khác giữa các quốc gia. Nếu scenario không khả dụng cho nước đang xét, activity liên quan cũng không tự xuất hiện chỉ vì nó có ở một nước khác. [Nguồn: SAP — Country/Region-Specific Scoping and Configuration](https://help.sap.com/doc/c38e987da8cf471f8888d703938f2ef1/SHIP3.0/en-US/SAPCentralBusinessConfiguration_ProjectExperience_en-US.pdf).

Vì vậy, phải đọc ma trận **quốc gia × quy trình**, không chỉ một danh sách quy trình chung cho toàn workspace.

## 4. Đối chiếu yêu cầu với nội dung quy trình chuẩn

Tìm scenario ứng viên theo tên nghiệp vụ, lĩnh vực và ID được xác nhận trong catalog của phiên bản. Đọc mô tả cùng tài liệu quy trình/test script đúng country/region và điều kiện.

Không chỉ đọc tiêu đề. Cần xác định:

- Sự kiện bắt đầu và kết thúc có khớp yêu cầu không.
- Vai trò nào thực hiện từng bước.
- Chứng từ nguồn/đích và quan hệ tham chiếu.
- Biến thể chuẩn nào đã bao gồm; ngoại lệ nào chưa thấy.
- Tổ chức, dữ liệu chủ, tích hợp và quyền cần có.
- Tác động lượng, tài chính và kiểm soát chi phí.

Fit-to-Standard giúp khảo sát cách quy trình chuẩn đáp ứng nhu cầu và ghi lại khoảng trống. Một danh sách discovery ban đầu là đầu vào để rà soát, không tự thay quyết định phạm vi sau khi đã hiểu quy trình. SAP mô tả việc rà soát quốc gia và quy trình từ assessment cùng các kết quả Fit-to-Standard trước khi hoàn tất scope. [Nguồn: SAP Learning — Defining Localizations and Scope](https://learning.sap.com/courses/configuring-sap-s4hana-cloud-public-edition-with-sap-central-business-configuration/defining-localizations-and-scope_b21b44bb-a7eb-418e-8c64-da171b2a4f18).

### Bảng ánh xạ yêu cầu

| Yêu cầu | Quốc gia/đơn vị | Quy trình ứng viên | Kết quả khảo sát | Phần cần làm rõ |
|---|---|---|---|---|
| R01 — mua nhập kho nhận một phần | A, công ty CA | Tên/ID đúng catalog | Đáp ứng/đáp ứng có điều kiện/chưa đáp ứng | Hóa đơn, trả hàng, dung sai |
| R02 — bán từ kho | A và B theo từng đơn vị | Tên/ID theo từng nước | Ghi riêng từng phạm vi | Hàng trả lại, tín dụng, tích hợp kho |
| R03 — sản xuất nội bộ | A, plant PA | Quy trình sản xuất được xác nhận | Đáp ứng có điều kiện | Master data, costing, xác nhận |

Các mã R01–R03 là mã yêu cầu học tập, không phải SAP scope item. Trong hồ sơ thật, giữ cả mã yêu cầu nội bộ và tên/ID scenario chính thức để truy vết.

## 5. Phân loại phụ thuộc trước khi đưa vào scope

Một phụ thuộc có thể là điều kiện công cụ bắt buộc hoặc điều kiện nghiệp vụ mà công cụ không kiểm hết.

| Nhóm phụ thuộc | Ví dụ | Ai cần xác nhận |
|---|---|---|
| Ràng buộc giữa scenario | Scenario cần nội dung khác hoặc không tương thích một lựa chọn | Functional và người phụ trách CBC theo thông báo/documentation |
| Quyết định tài chính nền | Ledger, tiền tệ hoặc cấu trúc tài chính cần quyết định sớm | Tài chính/kiểm soát chi phí và nhóm triển khai |
| Tổ chức | Company code, plant, tổ chức mua/bán và assignment | Chủ quy trình và functional tổ chức |
| Dữ liệu chủ | BP, vật tư, tài khoản, đối tượng chi phí | Chủ dữ liệu và chuyên gia phân hệ |
| Sản xuất | BOM, routing/master recipe, work center/resource, production version | Kỹ thuật, sản xuất, kế hoạch và costing |
| Hệ thống ngoài | WMS, MES, cổng NCC hoặc ngân hàng nếu có | Chủ kiến trúc và bên tích hợp |
| Quyền sử dụng | Scenario/thành phần cần điều kiện thương mại riêng | Người phụ trách thương mại/giải pháp có thẩm quyền |
| Triển khai/vận hành | Phần nào cần chuyển, dữ liệu/bước nào duy trì ở đích | Nhóm triển khai và vận hành |

Có cảnh báo dependency không có nghĩa tự động chấp nhận mọi scope phát sinh. Cần hiểu vì sao nội dung được thêm và trách nhiệm thực hiện tương ứng.

### 5.1. Theo cả chuỗi, không chỉ tiền đề trực tiếp

Nếu quy trình A cần B và B cần C, phải đánh giá cả C. Có thể dùng đồ thị:

```mermaid
flowchart LR
    FIN[Quyết định và cấu trúc tài chính] --> ORG[Tổ chức cùng quan hệ]
    ORG --> MD[Dữ liệu chủ]
    MD --> BUY[Mua và nhận hàng]
    BUY --> INV[Đối chiếu hóa đơn/công nợ]
    MD --> PLAN[Kế hoạch và sản xuất]
    PLAN --> STOCK[Thành phẩm và giá trị]
    STOCK --> SELL[Bán từ kho]
    SELL --> AR[Doanh thu và phải thu]
    EXT[Tích hợp thực thi nếu có] --> PLAN
    EXT --> SELL
```

Hình là bản đồ nghiệp vụ minh họa, không phải đồ thị dependency chính thức của CBC. Ràng buộc chính thức phải đọc từ công cụ/tài liệu đúng bản; phụ thuộc nghiệp vụ cần được bổ sung bằng khảo sát.

### 5.2. Tương thích kỹ thuật chưa đủ đáp ứng nghiệp vụ

Công cụ có thể cho phép một tổ hợp scope nhưng dữ liệu, quyền hoặc ngoại lệ chưa được chuẩn bị. Nó cũng không thể thay người dùng xác nhận tỷ lệ BOM, giá thành hoặc điều kiện thanh toán đúng.

Một bộ scope hợp lệ về cấu trúc phải tiếp tục được chứng minh bằng các ca quy trình, gồm nhánh thành công và các ngoại lệ có ý nghĩa.

## 6. Các quyết định cần chốt từ giai đoạn ban đầu

Một số lựa chọn có giới hạn sau khi xác nhận. Không coi mọi scope có thể thêm/bớt tùy ý như bộ lọc báo cáo.

CBC có quy tắc riêng cho các lựa chọn chỉ được thực hiện ban đầu, chẳng hạn những group ledger scenario trong bối cảnh được tài liệu mô tả. Sau xác nhận, không được giả định có thể xóa quốc gia, bundle hoặc scenario để quay lại như chưa chọn. [Nguồn: SAP Help — Defining Scope, điều kiện xác nhận và giới hạn](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/3c391b7b79604a608e02d4914f6b1fbf/36afd912a1a944e2ab1b07e3de2c1ed3.html?locale=en-US).

Trước quyết định, cần kiểm:

- Đang là initial scope hay thay đổi sau triển khai.
- Quyết định nào chỉ được đưa ra ở giai đoạn hiện tại.
- Tài chính đã chốt nhu cầu báo cáo và phương án nền chưa.
- Country/scenario nào thuộc giai đoạn hiện tại, không chọn nhầm phạm vi tương lai.
- Có thông báo xung đột, bổ sung phụ thuộc hoặc giới hạn khác không.

Nếu phát hiện thiếu một quyết định có giới hạn sau xác nhận, làm rõ trước thao tác xác nhận. Đây là điều kiện trực tiếp của hoạt động scope, không phải lý do tạo thêm một luồng xin phép cho mọi việc đọc tài liệu hoặc chuẩn bị dữ liệu.

## 7. Xác định điều kiện khả dụng và quyền sử dụng

Một scenario có thể bị khóa hoặc có thông báo vì điều kiện quyền sử dụng, phạm vi đặc thù hoặc cơ chế mở nội dung. Đọc đúng trạng thái và documentation thay vì thử bỏ điều kiện.

Có thể chọn trong công cụ chưa chắc là bằng chứng đủ quyền thương mại. Ngược lại, đã có quyền sử dụng chưa chứng minh phạm vi đã được triển khai ở target. Giữ hai nguồn bằng chứng riêng.

Quy trình khảo sát:

1. Ghi tên/ID scenario cùng country và release.
2. Đọc mô tả, điều kiện và thông báo khóa/cảnh báo.
3. Xác nhận điều kiện thương mại/kỹ thuật qua người có trách nhiệm.
4. Xác định tác vụ cần thực hiện trong công cụ hoặc yêu cầu hỗ trợ theo tài liệu hiện hành.
5. Chỉ kết luận sẵn sàng lựa chọn khi phần bắt buộc đã được đáp ứng.

Không tạo yêu cầu hỗ trợ tự động cho mọi nội dung không thấy. Trước hết kiểm đúng release, country, catalog, công cụ và quyền người dùng.

## 8. Tình huống: phạm vi hai nước có quy trình khác nhau

### 8.1. Bối cảnh đã được thống nhất

Doanh nghiệp có:

- Công ty CA tại quốc gia A, plant PA: mua nguyên liệu, sản xuất FG01 và bán thành phẩm từ kho.
- Công ty CB tại quốc gia B, plant PB: mua hàng thương mại từ bên ngoài và bán từ kho, không sản xuất trong giai đoạn đầu.
- Các nhà cung cấp hoặc khách hàng có thể ở nhiều quốc gia; không dùng sự hiện diện đó để tự thêm đơn vị vận hành mới.
- Giai đoạn đầu không có chuyển hàng hoặc mua/bán liên công ty giữa CA và CB. Nếu phát sinh nhu cầu đó, phải khảo sát thành quy trình riêng.

Các tên A/B chỉ là nhãn. Bài không khẳng định tập quy trình này có sẵn tại mọi country trong Public Edition.

### 8.2. Chuyển nhu cầu thành ma trận quốc gia–quy trình

| Nhóm nhu cầu | A/CA/PA | B/CB/PB | Quyết định khảo sát |
|---|---|---|---|
| Nền kế toán và báo cáo cần cho từng đơn vị | Cần | Cần | Xác nhận nội dung và quyết định tài chính theo từng nước |
| Mua vật tư nhập kho | Cần cho nguyên liệu | Cần cho hàng thương mại | Kiểm đúng biến thể cho mỗi nơi |
| Nhận hàng, tồn kho, hóa đơn và công nợ | Cần | Cần | Không bỏ phần kế toán vì người yêu cầu thuộc kho |
| Sản xuất nội bộ | Cần | Ngoài giai đoạn đầu | Chỉ chọn nơi cần và khả dụng |
| Bán từ kho, hóa đơn và phải thu | Cần | Cần | Kiểm master data và quy tắc giao ở từng nước |
| Liên công ty | Chưa thuộc phạm vi | Chưa thuộc phạm vi | Không tự chọn vì có hai company code |
| WMS/MES riêng | Chưa chốt | Chưa chốt | Câu hỏi kiến trúc, không đánh dấu đã bao gồm |

“Ngoài giai đoạn đầu” của B không có nghĩa sản phẩm không hỗ trợ sản xuất tại B. Đây là quyết định dự án trong tình huống.

### 8.3. Truy vết đến ứng viên scope

Với từng ô “Cần”, functional tìm scenario chính thức trong catalog của country/release, đọc bước và biến thể. Giữ tên/ID thật trong hồ sơ; nếu có nhiều ứng viên, so với tiêu chí thay vì chọn tất cả để phòng thiếu.

Ví dụ, nhóm nhu cầu mua nhập kho phải được đánh giá về nhận một phần, đơn vị mua, hóa đơn theo tham chiếu và các trường hợp trả/điều chỉnh thuộc phạm vi. Nhóm sản xuất phải nêu rõ rời rạc, theo quy trình hay mô hình khác; không xem tên “Manufacturing” là đủ.

Nếu scenario của A không khả dụng ở B, ghi là khoảng trống khả dụng cho tổ hợp đó và đánh giá phương án được hỗ trợ. Không chọn một nước khác chỉ để activity xuất hiện.

## 9. Tính kết quả nghiệp vụ để kiểm phạm vi liên phân hệ

### 9.1. Nhánh A: sản xuất và bán thành phẩm

Bộ số độc lập của CA/PA:

| Dữ kiện | Giá trị |
|---|---:|
| RM01 được mua, nhận và lập hóa đơn | 200 chiếc |
| Giá RM01 | 20.000 VND/chiếc |
| FG01 cần sản xuất | 100 chiếc |
| BOM giả định | 2 RM01 cho 1 FG01 |
| Chi phí chuyển đổi cho 100 FG01 | 1.000.000 VND |
| Giá trị nhập FG01 theo giả định đã thiết lập phù hợp | 50.000 VND/chiếc |
| Lượng FG01 bán/xuất/hóa đơn | 60 chiếc |
| Giá bán | 80.000 VND/chiếc |

Giả định không tồn đầu, hao hụt, thuế, phí, ngoại tệ, overhead hay chênh lệch. Toàn bộ số liệu trong mô hình giữ nguyên theo bảng; không có giao dịch khác. Chi phí chuyển đổi phát sinh qua cơ chế hoạt động/chi phí đã thiết kế, không mặc định là một hóa đơn phải trả mới. Chưa thanh toán hoặc thu tiền.

```text
Giá trị nhận RM01 = 200 × 20.000 = 4.000.000 VND.
RM01 tiêu dùng = 100 × 2 = 200 chiếc.
Chi phí sản xuất = 4.000.000 + 1.000.000 = 5.000.000 VND.
FG01 nhập kho = 100 × 50.000 = 5.000.000 VND.

FG01 xuất bán = 60 chiếc.
Giá vốn = 60 × 50.000 = 3.000.000 VND.
Doanh thu/phải thu = 60 × 80.000 = 4.800.000 VND.
FG01 còn = 40 chiếc, giá trị 2.000.000 VND.
```

Bộ số đòi hỏi các đoạn quy trình nối được: mua–nhận–hóa đơn, cấp phát–hoạt động–nhập thành phẩm và bán–xuất–hóa đơn. Chỉ chọn nội dung tạo lệnh chưa chứng minh đã bao phủ kế toán vật tư, chi phí và công nợ.

Các tác động kế toán ở mức chức năng cần kiểm:

| Sự kiện | Quan hệ giá trị kỳ vọng trong mô hình |
|---|---|
| Nhận RM01 | Nợ tồn RM01 4.000.000; Có GR/IR 4.000.000 |
| Hóa đơn mua | Nợ GR/IR 4.000.000; Có phải trả 4.000.000 |
| Sản xuất | Tiêu dùng RM01 4.000.000 và hoạt động 1.000.000 vào đối tượng sản xuất; đầu ra FG01 5.000.000 theo thiết kế |
| Xuất bán | Nợ giá vốn 3.000.000; Có tồn FG01 3.000.000 |
| Hóa đơn bán | Nợ phải thu 4.800.000; Có doanh thu 4.800.000 |

Tên tài khoản là chức năng, không ấn định số hiệu. Công cụ, tài khoản, loại tiền/sổ và cách ghi nhận chi phí thực tế phải được xác nhận theo môi trường. Kết quả cân số của bài không tự chứng minh mọi bước quyết toán/trạng thái lệnh đã hoàn tất.

### 9.2. Nhánh B: mua và bán hàng thương mại

Bộ số độc lập của CB/PB, không cộng với CA:

- Mua/nhận/lập hóa đơn 50 chiếc TR01, giá 70.000 VND/chiếc.
- Bán/xuất/lập hóa đơn 20 chiếc, giá bán 100.000 VND/chiếc.
- Giá vốn giữ 70.000 VND/chiếc; không tồn đầu, thuế, phí, ngoại tệ, chênh lệch hoặc giao dịch khác.
- Chưa thu/chi tiền.

```text
Giá trị mua = 3.500.000 VND.
Giá vốn bán = 1.400.000 VND.
Doanh thu/phải thu = 2.000.000 VND.
Tồn cuối = 30 chiếc, giá trị 2.100.000 VND.
Phải trả chưa thanh toán = Có 3.500.000 VND.
GR/IR sau nhận/hóa đơn khớp đủ = 0.
```

Nhánh B không cần lệnh sản xuất trong bộ dữ kiện. Không tạo lệnh hoặc chọn quy trình sản xuất chỉ để làm ma trận hai nước giống nhau.

## 10. Từ bộ số đến tiêu chí chọn scope

Bộ số không dùng để chọn scenario bằng tên tài khoản. Nó giúp xác định **kết quả cần được chuỗi quy trình bao phủ**.

| Tiêu chí | Bằng chứng cần khảo sát |
|---|---|
| Nhận một phần hoặc đầy đủ theo yêu cầu | Bước nhận, trạng thái đơn và lượng còn mở |
| Hóa đơn/công nợ đúng phạm vi | Vai trò, dữ liệu BP, chứng từ và journal entry |
| Sản xuất đúng lượng và chi phí | BOM, quy trình, nguồn lực, version và kết quả lệnh theo thiết kế |
| Giao hàng và giảm tồn đúng | Delivery, goods issue, kho và giá vốn |
| Hóa đơn bán/phải thu | Loại hóa đơn, trạng thái kế toán và tham chiếu |
| Báo cáo có thể đối chiếu | Nguồn, kỳ, tổ chức, tiền tệ và định nghĩa chỉ tiêu |
| Ngoại lệ bắt buộc | Ca sai/điều chỉnh có hành vi mong đợi, không chỉ đường đi chính |

Một scenario có mô tả gần đúng nhưng không đáp ứng nhánh bắt buộc cần được đánh dấu có khoảng trống. Có thể đề xuất quy trình chuẩn khác, cấu hình được cung cấp, mở rộng/tích hợp được hỗ trợ hoặc thay đổi nghiệp vụ; không tự cam kết phát triển tùy ý.

## 11. Rà soát scope trong CBC theo công việc đã được giao

### Bước 1 — Xác nhận workspace và target

Kiểm đúng project/workspace, loại môi trường, release/content và target liên quan. Một workspace demo không phải bằng chứng nội dung đã có tại hệ thống triển khai.

### Bước 2 — Đối chiếu quốc gia/vùng và ngôn ngữ

So danh sách với các đơn vị cùng giai đoạn triển khai đã chốt. Kiểm quyền lựa chọn, điều kiện công cụ và những quyết định chỉ áp dụng ban đầu.

### Bước 3 — Chọn/tìm ứng viên theo từng quốc gia

Dùng bundle làm điểm khởi đầu khi phù hợp, sau đó xem danh sách scenario thực tế. Mở mô tả thay vì chọn theo tên ngắn. Ghi lý do cho từng scenario trực tiếp và phần được thêm do phụ thuộc.

### Bước 4 — Đọc ràng buộc và xử lý khoảng trống

Xác định yêu cầu thêm tiền đề, lựa chọn không tương thích hoặc nội dung có điều kiện. Mỗi câu hỏi còn mở có người quyết định, dữ kiện cần thêm và phần bị ảnh hưởng.

### Bước 5 — Rà lại ma trận cuối

Dùng phần scope đã chọn và chức năng xuất/xem được môi trường cung cấp để đối chiếu country × scenario. So với bản yêu cầu, phụ thuộc và các lựa chọn nền.

### Bước 6 — Xác nhận scope khi điều kiện đã đủ

Nếu được giao thực hiện xác nhận, làm sau khi các quyết định và điều kiện bắt buộc đã được xử lý, theo quyền cùng vòng đời công cụ. Nếu bài chỉ yêu cầu khảo sát, đầu ra là ma trận và kết luận có bằng chứng, không tự xác nhận scope đang có.

### Bước 7 — Theo dõi triển khai và activity phát sinh

Sau xác nhận, theo dõi nội dung/activity liên quan cùng trạng thái đích. Lựa chọn scope không tự tạo đủ dữ liệu chủ hoặc hoàn tất các cấu hình chi tiết. Chỉ bàn giao là sẵn sàng vận hành sau các bước kiểm chứng phù hợp.

## 12. Dữ liệu import từ assessment cần được rà soát

Một file scope từ công cụ khảo sát giúp giảm nhập lại, nhưng vẫn có thể khác content version hoặc bundle definition của CBC. SAP nêu các điểm cần lưu ý khi importing scope, bao gồm những scenario có constraints hoặc khác điều kiện khả dụng. [Nguồn: SAP Help — Importing Scope](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/4d6edb7e901c401bbafcd42ab06f2866.html?locale=en-US).

Sau import, đối chiếu:

- Quốc gia có đúng mã và phạm vi giai đoạn không.
- Danh sách scenario có bị thêm, bỏ hoặc thay cách nhóm so với đầu vào không.
- Nội dung khóa/cảnh báo hoặc ràng buộc nào cần quyết định.
- Những gì được chọn chỉ là giả định khảo sát và chưa được chủ quy trình xác nhận.
- Các yêu cầu mới từ Fit-to-Standard đã được phản ánh chưa.

Không đánh dấu hoàn tất chỉ vì file được hệ thống chấp nhận. Lưu kết quả import cùng ma trận đã rà soát để giải thích sự khác biệt.

## 13. Quản lý khoảng trống và lựa chọn có điều kiện

| Vấn đề | Cách ghi cụ thể | Hành động tiếp theo |
|---|---|---|
| Chưa rõ biến thể nghiệp vụ | Chưa biết A mua dịch vụ hay hàng tồn | Chủ quy trình bổ sung sự kiện, dữ liệu và kết quả |
| Scenario chưa khả dụng ở nước cần | Tên/ID và country/release đã kiểm | Đánh giá phương án được hỗ trợ, không đổi country để né |
| Phụ thuộc phát sinh | Nội dung thêm và lý do công cụ/documentation | Xác nhận trách nhiệm, tác động và quyền sử dụng |
| Quyết định tài chính chưa chốt | Ledger/tiền tệ hoặc lựa chọn nền cụ thể | Tài chính quyết định trước mốc có giới hạn |
| Cần hệ thống ngoài | Sự kiện/dữ liệu cần trao đổi chưa có thiết kế | Chốt kiến trúc và giao tiếp |
| Nội dung có điều kiện thương mại | Trạng thái và nguồn xác nhận | Người phụ trách hoàn tất điều kiện phù hợp |
| Đường đi chính được hỗ trợ, ngoại lệ chưa có | Ví dụ trả hàng hoặc hủy/đảo chưa rõ | Khảo sát/kiểm thử riêng, không coi toàn yêu cầu đạt |

Không để “TBD” đứng một mình. Ghi câu hỏi, dữ kiện thiếu và ảnh hưởng đến quyết định scope. Một kết luận có điều kiện phải nói điều kiện gì, không dùng để che một yêu cầu chưa được đáp ứng.

## 14. Tiêu chí trước và sau xác nhận scope

### Trước xác nhận

- Yêu cầu có chủ sở hữu, biến thể cùng đầu ra rõ.
- Mỗi country được nối với đơn vị/quy trình thật sự cần trong giai đoạn.
- Scenario được khảo sát đúng bản và country, có mã/tên chính thức trong hồ sơ.
- Phụ thuộc, xung đột, điều kiện thương mại và quyết định nền đã được xử lý ở mức cần thiết.
- Target, quyền thao tác và vòng đời thay đổi được xác nhận.
- Có ma trận cùng ca kiểm chứng dự kiến cho các đoạn liên phân hệ.

### Sau xác nhận và triển khai

- Nội dung đến đúng môi trường/ngữ cảnh, không chỉ workspace ở trạng thái thuận lợi.
- Activity cần thiết được nhận diện và các giá trị chi tiết được duy trì/triển khai.
- Dữ liệu tổ chức, dữ liệu chủ, quyền và tích hợp đủ điều kiện.
- Giao dịch tạo được đúng chứng từ, trạng thái, lượng và giá trị.
- Khoảng trống còn lại có quyết định rõ trước phạm vi sử dụng tương ứng.

Hai nhóm tiêu chí phục vụ các mốc khác nhau. Không trì hoãn mọi quyết định phạm vi đến khi đã có giao dịch, nhưng cũng không dùng quyết định phạm vi như bằng chứng giao dịch đã được kiểm.

## 15. Những lỗi chọn phạm vi thường gặp

| Lỗi | Hậu quả |
|---|---|
| Chọn quốc gia theo nơi có khách hàng | Thêm nội dung không phản ánh đơn vị vận hành cần triển khai |
| Dùng ngôn ngữ thay bản địa hóa | Phạm vi quy trình/tài chính vẫn thiếu |
| Chọn cùng bundle cho mọi nước rồi mặc định như nhau | Bỏ sót khác biệt khả dụng và nhu cầu từng đơn vị |
| Chọn tên “Manufacturing” mà chưa rõ loại hình | Master data và quy trình thực hiện không khớp |
| Bỏ kế toán/chi phí vì yêu cầu do logistics gửi | Không giải thích được giá trị và công nợ cuối chuỗi |
| Chọn hết để phòng dùng sau | Phát sinh cam kết và ràng buộc chưa được đánh giá |
| Duyệt assessment mà chưa Fit-to-Standard | Giữ giả định sai về cách quy trình chuẩn đáp ứng |
| Tự bỏ tiền đề do công cụ thêm | Tổ hợp không nhất quán hoặc thiếu chức năng cần dùng |
| Dùng scope của demo như bản triển khai | Chưa chứng minh đúng target/dữ liệu/quyền |
| Xác nhận rồi mới hỏi nhu cầu ledger | Có thể gặp giới hạn không chỉnh được theo cách thông thường |

Phạm vi tốt là phạm vi đủ để thực hiện yêu cầu đã chốt cùng các điều kiện cần thiết, có khả năng giải thích và kiểm chứng. Không đo chất lượng bằng số dấu chọn.

## 16. Bài tập tự đối chiếu

Một doanh nghiệp triển khai giai đoạn đầu:

- Công ty CX ở quốc gia X mua, giữ tồn và bán VT01.
- Công ty CY ở quốc gia Y mua nguyên liệu và sản xuất FG02, chưa bán trực tiếp trong giai đoạn này.
- CX mua từ nhà cung cấp quốc gia Z; chưa có đơn vị kinh doanh tại Z trong dữ kiện.
- Có yêu cầu báo cáo tập đoàn nhưng quyết định tài chính nền chưa được chốt.
- Hai công ty chưa có giao dịch liên công ty thuộc giai đoạn đầu.

Bộ số độc lập của CY: sản xuất 50 FG02, mỗi FG02 cần 3 RM02; RM02 giá 10.000 VND/chiếc; chi phí chuyển đổi cả lệnh 250.000 VND. Không hao hụt, overhead hoặc chênh lệch; đầu ra được giả định định giá phù hợp tổng chi phí. Chưa có bán hay xuất khác.

Trả lời trước khi xem đối chiếu:

1. Có tự chọn quốc gia Z chỉ từ dữ kiện nhà cung cấp không?
2. Có cần chọn giống quy trình mua–sản xuất–bán cho cả X và Y không?
3. Việc có hai company code có tự yêu cầu chọn quy trình liên công ty không?
4. Quyết định tài chính nền chưa chốt cần được xử lý ở mốc nào?
5. Nhu cầu RM02, chi phí vật tư, tổng chi phí và giá trị quy đổi FG02 của mô hình là bao nhiêu?
6. Chọn được scenario sản xuất có chứng minh đủ dữ liệu để chạy lệnh không?

### Tự đối chiếu

Không tự chọn Z chỉ từ quốc tịch nhà cung cấp. Cần xác định đơn vị/quy trình xuyên biên giới và nội dung phù hợp, không suy thêm hoạt động chưa được nêu.

Ma trận phải phản ánh X cần mua–tồn–bán, Y cần mua–tồn–sản xuất theo phạm vi giai đoạn; kiểm khả dụng từng country/release. Hai company code không tự tạo nhu cầu giao dịch liên công ty nếu không có sự kiện đó trong thiết kế.

Quyết định tài chính có ràng buộc ban đầu phải được làm rõ trước mốc xác nhận scope liên quan, theo đúng documentation. Không đánh dấu đủ điều kiện chỉ vì các nhóm vận hành đã chọn scenario.

```text
RM02 cần = 50 × 3 = 150 chiếc.
Chi phí vật tư = 150 × 10.000 = 1.500.000 VND.
Tổng chi phí mô hình = 1.500.000 + 250.000 = 1.750.000 VND.
Chi phí quy đổi FG02 = 1.750.000 / 50 = 35.000 VND/chiếc.
```

Đây là kỳ vọng mô hình, không tự thiết lập giá chuẩn. Cần vật tư, BOM, routing/master recipe, nguồn lực, production version cùng dữ liệu giá/chi phí và tổ chức phù hợp quy trình. Chọn scenario chưa tạo đủ hoặc kiểm đúng tất cả những dữ liệu đó.

## 17. Kết quả cần bàn giao

Bàn giao ma trận yêu cầu–quốc gia–quy trình, danh sách scenario chính thức đúng phiên bản, các phụ thuộc và quyết định còn mở, cùng tiêu chí kiểm thử liên phân hệ. Mỗi lựa chọn phải có lý do và phạm vi áp dụng; mỗi khoảng trống phải có người xử lý cùng bước tiếp theo.

Khi đi từ nhu cầu đến lựa chọn theo cách này, functional có thể giải thích vì sao một nội dung cần có, vì sao một nước không dùng cùng tập quy trình với nước khác và dữ liệu nào cần chuẩn bị tiếp. Đó là cơ sở để xác nhận scope có chủ đích, triển khai đúng target và kiểm chứng kết quả bằng chứng từ, số lượng, giá trị cùng bút toán.