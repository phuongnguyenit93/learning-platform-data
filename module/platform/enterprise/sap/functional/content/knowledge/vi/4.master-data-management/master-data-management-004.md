# Dữ liệu G/L account, tài khoản đối chiếu và liên kết với kế toán quản trị

## Mục tiêu học tập

Một tài khoản có số và tên đúng chưa chắc đã dùng được cho giao dịch. Nó còn cần dữ liệu trong đúng company code, loại tài khoản phù hợp, các kiểm soát ghi sổ và phần liên kết với kế toán quản trị khi áp dụng. Với công nợ, cần thêm quan hệ giữa khách hàng hoặc nhà cung cấp với tài khoản đối chiếu để dữ liệu sổ phụ và sổ cái cùng được cập nhật đúng.

Người làm SAP Functional phải hiểu cả dữ liệu tài khoản và cách tài khoản đi vào nghiệp vụ mua hàng, bán hàng, sản xuất, logistics, FI và CO. Điều cần chứng minh không chỉ là “tài khoản đã tạo” mà là giao dịch đúng bản chất, đúng đối tác, đúng đối tượng chi phí và có thể đối chiếu.

Sau bài học, bạn có thể:

- Phân biệt dữ liệu G/L ở chart of accounts, company code và phần CO liên quan.
- Giải thích cơ chế tài khoản đối chiếu của sổ phụ phải thu/phải trả.
- Phân biệt reconciliation account, clearing account và các khái niệm dễ nhầm.
- Xác định cost element và cách liên kết FI–CO theo ECC hoặc S/4HANA.
- Thiết kế dữ liệu và kiểm chứng bằng chứng từ, khoản mở, số dư và đối tượng quản trị.

Các mã tài khoản trong bài là mã học tập, không phải hệ thống tài khoản pháp định hoặc khuyến nghị dùng nguyên trong dự án. Tên trường, công cụ duy trì và khả năng thay đổi phụ thuộc sản phẩm, release và edition SAP thực tế.

## 1. G/L account không chỉ là một dòng trong danh mục tài khoản

### 1.1. Bản chất nghiệp vụ

G/L account, hay tài khoản sổ cái, phân loại và ghi nhận các giá trị tài chính. Mỗi tài khoản cần có mục đích rõ: tồn kho, công nợ, doanh thu, chi phí, tiền hoặc loại giá trị khác.

Cần tách bốn câu hỏi:

| Câu hỏi | Thành phần liên quan |
|---|---|
| Giá trị thuộc loại tài sản, nợ, doanh thu hay chi phí nào? | G/L account và loại tài khoản |
| Thuộc bộ sổ và đơn vị kế toán nào? | Company code, ledger và các thiết lập kế toán |
| Chi tiết theo đối tác hoặc tài sản nào? | Sổ phụ và đối tượng tương ứng |
| Trách nhiệm chi phí hoặc kết quả thuộc đâu? | Cost center, order, profit center hoặc chiều phân tích liên quan |

Không tạo một tài khoản mới cho mọi phòng ban hoặc mọi khách hàng chỉ để tách báo cáo. Có thể dùng cùng tài khoản với đối tượng quản trị hoặc sổ phụ phù hợp. Ngược lại, không gộp các bản chất hạch toán khác nhau vào một tài khoản chỉ vì muốn giảm số mã.

### 1.2. Chart of accounts tạo phần dùng chung

Operating chart of accounts là hệ thống tài khoản dùng cho hạch toán hoạt động trong mô hình được chọn. Các company code cùng sử dụng chart có thể chia sẻ phần định nghĩa tài khoản, trong khi có những kiểm soát theo từng company code.

Cần phân biệt chart hoạt động với chart hoặc số tài khoản thay thế phục vụ báo cáo địa phương, nhóm tài khoản báo cáo và ánh xạ hợp nhất. Cùng một mã trong hai chart khác nhau chưa chắc cùng nghĩa; vì vậy, khóa danh mục không nên chỉ có số tài khoản thiếu ngữ cảnh chart.

## 2. Các phần dữ liệu chủ của G/L account

### 2.1. Chart of accounts data

Phần này xác định nhận dạng và phân loại dùng chung của tài khoản trong chart, như mã, tên, account group và loại tài khoản theo mô hình sản phẩm.

Một thay đổi tại phần dùng chung có thể ảnh hưởng nhiều company code sử dụng chart. Do đó, yêu cầu “đổi tên cho dễ hiểu ở một công ty” cần được xem trong phạm vi tác động rộng hơn trước khi sửa tên chung.

### 2.2. Company code data

Phần theo company code điều khiển cách tài khoản được sử dụng ở đơn vị kế toán cụ thể. Những thuộc tính thường cần đánh giá gồm tiền tệ tài khoản, thuế, nhóm trạng thái trường, chặn ghi sổ, loại tài khoản đối chiếu khi áp dụng và cách quản lý các dòng.

Một tài khoản đã tồn tại trong chart nhưng chưa có phần company code cần thiết có thể chưa dùng để ghi sổ tại company code đó. Hành động đúng có thể là mở rộng dữ liệu, không phải tạo một tài khoản khác số để tránh lỗi.

### 2.3. Phần dữ liệu liên quan controlling area

Với tài khoản được dùng như cost element trong S/4HANA, cần kiểm tra phần dữ liệu CO như cost element category trong controlling area liên quan. Cách trình bày trên ứng dụng có thể gộp nhiều phần trong một màn hình; điều đó không làm mất phạm vi ngữ nghĩa của từng thuộc tính.

SAP mô tả G/L account master gồm chart of accounts area, company-code-specific area và controlling-area-specific area cho các loại tài khoản chi phí/doanh thu liên quan. Hãy xác minh đúng view dữ liệu khi đọc hoặc nạp. [SAP Help — G/L Account Master Data](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/381146531c9eac48e10000000a423f68.html).

| Phần dữ liệu | Phạm vi cần ghi trong hồ sơ | Ví dụ kiểm tra |
|---|---|---|
| Chart | Chart và số tài khoản | Tên, account group, phân loại |
| Company code | Company code và tài khoản | Tiền tệ, thuế, field status, reconciliation indicator nếu dùng |
| CO liên quan | Controlling area và tài khoản/cost element theo mô hình | Category, cách được phép sử dụng và đối tượng nhận |

Không sao chép vị trí trường từ một ảnh màn hình rồi coi đó là đặc tả cho mọi phiên bản hoặc mọi ứng dụng.

## 3. Những thuộc tính ảnh hưởng trực tiếp tới hành vi ghi sổ

| Thuộc tính | Điều functional phải quyết định hoặc xác minh |
|---|---|
| Loại tài khoản | Bản chất cân đối hay kết quả, hoặc loại cụ thể của sản phẩm; cách xử lý năm tài chính liên quan |
| Account group | Phân nhóm dữ liệu chủ, khoảng số và kiểm soát trường theo cấu hình |
| Tiền tệ tài khoản | Những đồng tiền giao dịch được phép dùng và cách giữ giá trị theo mô hình |
| Tax category và kiểm soát thuế | Giao dịch có dùng mã thuế không, loại nào và điều kiện liên quan |
| Reconciliation account for account type | Tài khoản có nhận cập nhật từ sổ phụ nào như customer, supplier hoặc asset không |
| Open item management | Có cần theo dõi từng dòng đang mở/đã bù trừ trên tài khoản G/L không |
| Field status group | Trường nhập liệu nào được yêu cầu, tùy chọn hoặc ẩn khi ghi sổ, kết hợp các điều khiển khác |
| Only automatic postings nếu áp dụng | Có giới hạn ghi trực tiếp theo mục đích kiểm soát không |
| Blocking/deletion-related status | Có được dùng cho giao dịch mới hay không và ở phạm vi nào |
| Thuộc tính CO | Tài khoản phục vụ loại dòng chi phí/doanh thu nào, cần đối tượng nhận gì |

### 3.1. Tiền tệ tài khoản không chỉ là nhãn hiển thị

Tài khoản đặt theo tiền tệ company code có thể hỗ trợ ghi bằng nhiều tiền tệ giao dịch trong mô hình liên quan; tài khoản đặt một ngoại tệ cụ thể có thể giới hạn cách ghi khác. Cần xác minh hành vi theo hệ thống, cùng biểu diễn tiền tệ trên báo cáo.

Không đổi tiền tệ tài khoản đã phát sinh để sửa một số dư nhìn không đúng mà chưa phân tích. Trước tiên kiểm tra tiền tệ giao dịch, tiền tệ company code, ledger và cách báo cáo chuyển đổi.

### 3.2. Field status có nhiều nguồn ảnh hưởng

Account group điều khiển các trường trong dữ liệu chủ khác với field status group dùng cho dòng ghi sổ. Khi ghi chứng từ, trạng thái trường từ tài khoản và posting key cùng những kiểm soát ứng dụng liên quan có thể được kết hợp.

Một trường được đặt tùy chọn ở một nguồn không có nghĩa sẽ tùy chọn ở màn hình cuối. Xung đột “ẩn” với “bắt buộc” cần được xử lý; không thể chỉ bỏ một điều kiện mà không xem nguồn còn lại. SAP mô tả cơ chế liên kết field status và thông báo khi định nghĩa mâu thuẫn. [SAP Help — Linking Field Status Definitions](https://help.sap.com/docs/SAP_ERP/34e83d3c59844048bb8289f00ce23ddd/ef4ad953189a424de10000000a174cb4.html?version=6.18.latest).

Nếu giao dịch chi phí cần đối tượng CO nhưng màn hình không cho nhập hoặc nguồn không dẫn xuất được, cần xem cả phân loại tài khoản, dữ liệu đối tượng và field status. Không dùng một cost center mặc định bất kỳ để mọi chứng từ lưu được.

### 3.3. Open item management khác khả năng xem dòng chi tiết

Open item management theo dõi các dòng chưa bù trừ và đã bù trừ trên tài khoản G/L phù hợp. Việc xem line item là nhu cầu báo cáo; khả năng hiển thị và cấu trúc dòng còn phụ thuộc nguồn dữ liệu và sản phẩm.

Một tài khoản có thể cần xem chi tiết mà không dùng quản lý khoản mở G/L. Ngược lại, tài khoản trung gian cần đối chiếu từng khoản thường cần cơ chế bù trừ thích hợp. Không bật open item management cho mọi tài khoản chỉ để “xem được chi tiết”.

Với tài khoản đối chiếu AR/AP, khoản mở được quản lý theo customer/supplier ở sổ phụ. Không áp cách quản lý khoản mở của một clearing G/L thông thường vào reconciliation account mà bỏ qua điều kiện của hệ thống.

## 4. Tài khoản đối chiếu: nối sổ phụ với sổ cái

### 4.1. Cơ chế cơ bản

Reconciliation account là tài khoản G/L nhận cập nhật từ một loại sổ phụ. Ví dụ, khi ghi nhận hóa đơn vào tài khoản nhà cung cấp, hệ thống đồng thời cập nhật tài khoản đối chiếu phải trả tương ứng.

Không phải một thao tác ở AP xong rồi cuối tháng mới nhập lại tổng tiền vào G/L. Quan hệ được dùng ngay trong ghi nhận theo mô hình tích hợp.

```mermaid
flowchart LR
    I[Hóa đơn nhà cung cấp] --> V[Khoản công nợ theo supplier]
    V --> R[Tài khoản đối chiếu AP trong G/L]
    I --> E[Chi phí hoặc tài khoản đối ứng theo nghiệp vụ]
    E --> C[Đối tượng CO nếu áp dụng]
```

Mũi tên thể hiện quan hệ ghi nhận và phân tích của cùng sự kiện; không phải các lần phát sinh tiền độc lập để cộng lại.

### 4.2. Hai đầu dữ liệu phải khớp

Cần kiểm tra:

1. Trong G/L master tại company code, tài khoản được đánh dấu là reconciliation account cho đúng account type.
2. Trong dữ liệu customer/supplier của company code, tài khoản đối chiếu được gán đúng.
3. Đối tượng, trạng thái và điều kiện giao dịch cho phép dùng quan hệ đó.
4. Chứng từ thực tế cập nhật đúng sổ phụ và G/L.

Tài khoản đối chiếu cho customer không thể được coi là tài khoản AP chỉ vì tên tài khoản ghi “công nợ”. Loại sổ phụ và quan hệ dữ liệu phải phù hợp.

SAP nêu tài khoản đối chiếu được định nghĩa qua account type trong G/L master, còn quan hệ với từng tài khoản sổ phụ nằm trong master của sổ phụ. Những tài khoản này không dùng cho ghi sổ G/L thủ công trực tiếp trong nghiệp vụ thông thường. [SAP Help — Define Reconciliation Account for Account Type](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/e55549ee96814207af9232a7688dd64a/d791d7531a4d414de10000000a174cb4.html?version=2022.3_UPA).

### 4.3. Nhiều đối tác có thể dùng chung một tài khoản đối chiếu

Ví dụ, nhiều supplier trong nước có thể cùng cập nhật tài khoản đối chiếu “phải trả thương mại trong nước” nếu thiết kế phù hợp. Chi tiết từng đối tác vẫn nằm ở sổ phụ.

Khi đó, đối chiếu G/L phải xem tổng của đúng tập supplier và các giao dịch thuộc tài khoản liên quan. Không so tổng reconciliation account với riêng số dư một nhà cung cấp rồi kết luận chênh lệch.

Cũng không tự tạo một G/L reconciliation account riêng cho mỗi supplier nếu mục tiêu chỉ là theo dõi đối tác. Đó là nhiệm vụ của sổ phụ, trừ khi có một nhu cầu phân loại khác được xác nhận.

### 4.4. Những giao dịch đặc biệt cần phạm vi riêng

Các nghiệp vụ special G/L, khoản ứng trước hoặc xử lý đặc thù có thể cập nhật tài khoản đối chiếu khác theo thiết kế. Khi đối chiếu, phải biết những khoản nào thuộc tài khoản thông thường và những khoản nào thuộc phạm vi khác.

Việc thay reconciliation account trong master không tự di chuyển mọi số dư và chứng từ đã ghi sang tài khoản mới. Nếu cần thay đổi, phải đánh giá lịch sử, khoản mở, chứng từ điều chỉnh và công cụ được hỗ trợ theo sản phẩm. Không sửa master để làm báo cáo cuối kỳ có vẻ khớp rồi bỏ phần chuyển đổi.

## 5. Phân biệt tài khoản đối chiếu với các tài khoản trung gian

| Khái niệm | Mục đích | Ví dụ điểm kiểm tra |
|---|---|---|
| Reconciliation account AR/AP | Cập nhật G/L từ chi tiết customer/supplier | Tổng sổ phụ và G/L theo đúng phạm vi |
| GR/IR clearing account | Trung gian giữa nhận hàng và nhận hóa đơn theo nghiệp vụ mua liên quan | Lượng/giá trị nhận với hóa đơn, tham chiếu đơn mua |
| Bank clearing account | Theo dõi phần thanh toán đang chờ hoặc trung gian ngân hàng theo thiết kế | Chứng từ thanh toán, sao kê và bù trừ |
| Tài khoản ngân hàng hoặc mô hình bank reconciliation account | Phục vụ mô hình kế toán tiền/ngân hàng của sản phẩm | Quan hệ với tài khoản ngân hàng và quy trình riêng |
| Tài khoản chi phí | Phân loại chi phí; có thể liên quan đối tượng CO | Bản chất khoản chi và người/đối tượng chịu phí |
| Tài khoản chi phí thứ cấp trong S/4HANA | Biểu diễn dòng chi phí nội bộ theo loại giao dịch CO | Phân bổ, hoạt động, settlement và category phù hợp |

“Đối chiếu” theo ngôn ngữ thông thường không làm mọi tài khoản cần đối chiếu trở thành reconciliation account cho customer/vendor. GR/IR thường cần đối chiếu nhưng không vì vậy gán nó làm tài khoản phải trả trong supplier master.

Một số sản phẩm dùng thuật ngữ bank reconciliation account cho mô hình tài khoản tiền. Không đồng nhất thuộc tính ngân hàng đó với reconciliation account cho account type customer/supplier của bài.

## 6. Liên kết G/L với kế toán quản trị

### 6.1. Tài khoản nói “chi phí gì”, đối tượng CO nói “chi phí cho đâu”

Một dòng chi phí có thể mang:

- Tài khoản: điện, bảo trì hoặc loại chi phí đã thiết kế.
- Company code: đơn vị kế toán.
- Cost center, order, WBS hoặc đối tượng nhận thích hợp: trách nhiệm và mục đích tập hợp chi phí.
- Profit center và các chiều khác: phân tích trách nhiệm kết quả theo quy tắc nguồn.

Cost element category điều khiển loại sử dụng trong CO; nó không tự chỉ định cost center cụ thể cho mọi giao dịch. Field status cho nhập cost center cũng chưa đủ chứng minh người dùng chọn đúng cost center.

Không phải mọi dòng cân đối đều cần một cost center. Mua tồn kho có thể mới ghi nhận tài sản; khi vật tư được xuất dùng, giá trị mới chuyển tới đối tượng chi phí theo bản chất giao dịch.

### 6.2. ECC và S/4HANA có mô hình master khác nhau

| Nội dung | ECC theo mô hình cost element truyền thống | S/4HANA |
|---|---|---|
| Primary cost element | Có dữ liệu cost element liên hệ với G/L phù hợp | Là phần của mô hình tài khoản G/L liên quan CO |
| Secondary cost element | Đối tượng cost element cho dòng nội bộ, không phải G/L account thông thường theo mô hình đó | Là tài khoản G/L loại secondary costs với category phù hợp |
| Duy trì | Cần xem cả G/L và dữ liệu cost element theo controlling area khi áp dụng | Duy trì mô hình tài khoản tích hợp và phần CO liên quan |
| Kiểm chứng | FI và CO cùng phản ánh đúng dữ kiện trong mô hình nguồn | Tài khoản, category và đối tượng nhận đúng trong mô hình Universal Journal |

SAP mô tả cost elements trong S/4HANA là một phần của chart of accounts, được biểu diễn như loại tài khoản G/L; không còn cần duy trì cost element master riêng theo cách cũ. [SAP Help — Cost Elements](https://help.sap.com/docs/PRODUCT_ID/5e23dc8fe9be4fd496f8ab556667ea05/82c2b70ff84c4eebb14fe45c12d5aed4.html).

Không viết một hướng dẫn tạo cost element riêng của ECC rồi áp nguyên cho S/4HANA. Ngược lại, không coi nguồn ECC đã có G/L chi phí là chắc chắn đủ mọi dữ liệu CO cần thiết.

### 6.3. Category phải phù hợp loại dòng giá trị

Ví dụ category thường gặp gồm 01 cho chi phí sơ cấp/thu giảm chi phí, 11 cho doanh thu và các category thứ cấp theo loại phân bổ hoặc settlement. Không gán category theo cảm giác hoặc chỉ dựa vào đầu số tài khoản.

Category quyết định những giao dịch CO được phép dùng. Một tài khoản secondary cost dùng trong phân bổ nội bộ không phải tài khoản người dùng có thể tùy ý nhập hóa đơn nhà cung cấp vào để thay cho chi phí bên ngoài. [SAP Help — Cost Element Categories](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/8196ebe296f54f9990eca346df4e02b4.html).

Một số phương pháp phân bổ giữ tài khoản sơ cấp, phương pháp khác dùng tài khoản thứ cấp. Phải chọn cơ chế cụ thể rồi xác định loại tài khoản/category tương ứng, không nói mọi phân bổ đều dùng cùng loại tài khoản.

### 6.4. Tích hợp không loại bỏ kiểm tra ngữ nghĩa

Universal Journal giúp tích hợp dữ liệu tài chính và quản trị trong S/4HANA. Tuy nhiên, một dòng có thể đúng số tiền nhưng sai tài khoản, cost center, profit center hoặc kỳ. Việc FI và CO dùng nền tảng dữ liệu tích hợp không làm dữ liệu chủ sai tự sửa được.

Khi đối chiếu, cần chọn cùng ledger, tiền tệ, ngày và tập chứng từ. Không cộng dữ liệu từ nhiều góc nhìn hoặc nhiều ledger như các giao dịch độc lập.

## 7. Ví dụ xuyên sổ phụ, sổ cái và CO

### 7.1. Dữ liệu chủ và giả định

Một company code giả lập VN01 dùng VND. Hai supplier S1 và S2 cùng cập nhật tài khoản đối chiếu AP **AP-TRADE**; customer C1 cập nhật tài khoản đối chiếu AR **AR-TRADE**.

Các tài khoản **EXP-SERVICE** và **REV-SERVICE** dùng cho chi phí và doanh thu dịch vụ trong ca. Hai cost center là **CC-ADM** và **CC-PROD**; các đối tượng và tài khoản có dữ liệu đúng phạm vi và hiệu lực. Tài khoản chi phí và loại CO đã được thiết kế phù hợp với các dòng cần dùng.

Số liệu trình bày theo **triệu VND**. Không có số dư đầu kỳ, thuế, chiết khấu, tỷ giá, ghi nhận doanh thu bổ sung, đảo hoặc giao dịch khác trong tập đối chiếu. Các bước cùng phạm vi kỳ và tiền tệ đã chọn. Phần thanh toán được trình bày gộp với ngân hàng để tập trung vào công nợ; hệ thống thực tế có thể có tài khoản trung gian và bước sao kê riêng.

### 7.2. Ghi nhận chi phí và phải trả

| Sự kiện | Bút toán khái niệm | Kết quả CO |
|---|---|---|
| Hóa đơn dịch vụ của S1, 6 triệu | Nợ EXP-SERVICE 6; Có S1/AP-TRADE 6 | CC-ADM nhận 6 triệu chi phí |
| Hóa đơn dịch vụ của S2, 4 triệu | Nợ EXP-SERVICE 4; Có S2/AP-TRADE 4 | CC-PROD nhận 4 triệu chi phí |

Cách viết “S1/AP-TRADE” thể hiện một dòng vào supplier và quan hệ cập nhật tài khoản đối chiếu, không phải hai dòng Có độc lập mỗi dòng 6 triệu.

Sau hai hóa đơn:

| Chỉ tiêu | Kết quả |
|---|---:|
| Phải trả S1 | 6 triệu |
| Phải trả S2 | 4 triệu |
| AP-TRADE | Dư Có 10 triệu |
| Chi phí dịch vụ của ca | 10 triệu |
| Chi phí CC-ADM và CC-PROD | 6 và 4 triệu |

Đối chiếu đúng là tổng phải trả thuộc AP-TRADE của S1 và S2 bằng 10 triệu. Không so riêng S1 là 6 với G/L là 10 để báo chênh lệch 4 triệu.

### 7.3. Thanh toán một phần S1

Trả 2 triệu cho S1: Nợ S1/AP-TRADE 2; Có ngân hàng 2 theo cách trình bày gộp.

Kết quả:

- S1 còn nghĩa vụ phải trả ròng **4 triệu**.
- S2 còn **4 triệu**.
- AP-TRADE dư Có **8 triệu**.
- Chi phí gốc vẫn **10 triệu**, vì thanh toán giảm công nợ và tiền, không ghi lại chi phí dịch vụ.

Cách hiển thị khoản mở phụ thuộc phương thức xử lý thanh toán một phần hoặc residual item. Tổng nghĩa vụ ròng nêu trên chưa mô tả duy nhất các dòng nào có trạng thái open/cleared; muốn nghiệm thu trạng thái khoản mở phải xác định phương pháp cụ thể trước.

### 7.4. Ghi nhận doanh thu và phải thu

Lập hóa đơn dịch vụ cho C1 trị giá 9 triệu: Nợ C1/AR-TRADE 9; Có REV-SERVICE 9 theo mô hình đơn giản đã nêu. Sau đó thu 3 triệu: Nợ ngân hàng 3; Có C1/AR-TRADE 3 ở cách trình bày gộp.

Kết quả phải thu ròng của C1 là **6 triệu**, AR-TRADE dư Nợ **6 triệu**. Doanh thu vẫn **9 triệu**; thu tiền không làm doanh thu phát sinh thêm lần nữa.

Tài khoản doanh thu và chiều phân tích phải được xác định đúng theo thiết kế bán dịch vụ. Không mặc định mọi doanh thu cần cost center thực như một dòng chi phí.

### 7.5. Phân bổ nội bộ từ CC-ADM sang CC-PROD

Chuyển 2 triệu chi phí theo phương pháp CO đã chọn. Giả định phương pháp trong ca ghi Có CC-ADM 2 và Nợ CC-PROD 2, dùng tài khoản/category phù hợp với phương pháp đó.

| Chỉ tiêu CO | Trước phân bổ | Tác động | Sau phân bổ |
|---|---:|---:|---:|
| CC-ADM | 6 | -2 | 4 triệu |
| CC-PROD | 4 | +2 | 6 triệu |
| Tổng hai đối tượng | 10 | 0 | 10 triệu |

Phân bổ không tạo thêm một hóa đơn S1/S2, không làm AP-TRADE tăng lại và không phải khoản chi ngân hàng mới. Tổng chi phí đối với bên ngoài của ca vẫn là 10 triệu.

Nếu báo cáo cộng chi phí gốc 10 với 2 triệu bên nhận mà bỏ 2 triệu ghi Có bên gửi, nó sẽ cho 12 triệu sai. Cũng không cộng báo cáo G/L 10 triệu với CO 10 triệu để kết luận doanh nghiệp có 20 triệu chi phí; đó là hai góc nhìn vào cùng cơ sở giá trị.

## 8. Quy trình chuẩn bị hoặc mở rộng G/L master

### Bước 1 — Chốt mục đích và nền tảng

Ghi loại nghiệp vụ, đối tượng, company code, chart, controlling area khi liên quan, release và edition. Xác định dùng lại tài khoản đã có hay cần tài khoản mới với lý do rõ.

Không dùng yêu cầu “cần một mã để hạch toán” thay cho quyết định về bản chất và cách báo cáo.

### Bước 2 — Thiết kế thuộc tính theo từng phần

Lập ma trận dữ liệu chart, company code và CO. Chốt tài khoản có phải reconciliation account không, có quản lý khoản mở G/L không, thuế và field status ra sao, phương thức tự động xác định nào sẽ dùng tài khoản.

Với reconciliation account, kiểm tra đồng thời dữ liệu customer/supplier. Với tài khoản chi phí, kiểm tra đối tượng CO và quy tắc dẫn xuất liên quan.

### Bước 3 — Kiểm tra cấu hình và dữ liệu phụ thuộc

Account group, field status group, hệ thống tài khoản, quyền và các quy tắc xác định phải sẵn sàng. Với MM hoặc SD, tài khoản được tự xác định qua cấu hình và dữ liệu nghiệp vụ; tạo G/L master không tự thiết lập mọi quan hệ định khoản.

Ví dụ, tồn kho và GR/IR cần cơ chế xác định tài khoản mua/tồn; doanh thu cần quy tắc xác định trong bán hàng. Reconciliation account thường được lấy từ phần dữ liệu sổ phụ và các quy tắc liên quan, có thể có biến thể cần phân tích riêng.

### Bước 4 — Duy trì bằng công cụ được hỗ trợ

Tùy hệ thống, có thể dùng chức năng G/L master phù hợp như FS00 trong môi trường hỗ trợ hoặc ứng dụng/configuration activity trên Fiori. Công cụ và thao tác cụ thể phải đúng edition; không coi một mã giao dịch là cách duy nhất trên mọi hệ thống.

Đọc lại các phần đã lưu. Nếu chỉ mở rộng company code, kiểm tra phần chart dùng chung có bị sửa ngoài ý định không. Nếu dùng bản mẫu, rà lại từng thuộc tính quan trọng thay vì tin mọi giá trị sao chép đều phù hợp.

### Bước 5 — Ghi sổ thử theo đúng nguồn nghiệp vụ

Dùng hóa đơn supplier cho tài khoản AP, hóa đơn customer/billing cho AR, nghiệp vụ MM/SD cho tài khoản xác định tự động và nghiệp vụ CO cho dòng phân bổ tương ứng.

Không dùng một bút toán G/L thủ công để nghiệm thu cơ chế reconciliation account hoặc xác định tài khoản tự động của nhận hàng. Phép thử phải đi qua đúng nguồn đã thiết kế.

### Bước 6 — Đối chiếu và lưu bằng chứng

Kiểm tra chứng từ, tài khoản, đối tác, tổ chức, ngày, tiền tệ và đối tượng CO. Đối chiếu khoản mở hoặc số dư theo đúng mục tiêu. Lưu dữ kiện và bộ lọc để người khác có thể kiểm tra lại.

## 9. Bộ kiểm chứng cho các nhóm tài khoản

| Nhóm kiểm tra | Tình huống | Bằng chứng cần có |
|---|---|---|
| Phạm vi master | Tài khoản có ở chart nhưng chưa mở một company code | Phát hiện phần thiếu, mở đúng phạm vi và đọc lại |
| Reconciliation AP/AR | Ghi hóa đơn đúng supplier/customer | Sổ phụ và G/L cập nhật đúng tài khoản, số tiền, company code |
| Ghi trực tiếp | Thử đường ghi G/L thủ công vào reconciliation account trong phạm vi kiểm thử | Không tạo đường ghi ngoài mô hình kiểm soát; thông báo phù hợp |
| Chi phí sơ cấp | Ghi hóa đơn chi phí với đối tượng nhận đúng | Tài khoản/category, cost center/order và giá trị đúng |
| Thiếu đối tượng CO | Bỏ dữ liệu nhận hoặc dùng dữ liệu không hiệu lực | Phản ứng đúng thiết kế, không mặc định sai đối tượng |
| Field status | Trường cần nhập và trường bị ẩn theo các nguồn cấu hình | Màn hình và kiểm tra hợp lệ không xung đột |
| Clearing G/L | Giao dịch có đối ứng và xử lý bù trừ theo thiết kế | Open/cleared và số dư đúng trong phạm vi |
| Xác định tự động | Nhận hàng, xuất dùng hoặc hóa đơn bán theo ca | Tài khoản đúng dựa trên quy tắc và dữ liệu nguồn |
| Phân bổ nội bộ | Dòng gửi/nhận và chạy lại hoặc đảo khi thuộc phạm vi | Đúng category, đối tượng và tổng giá trị; không trùng |
| Báo cáo | So sánh sổ phụ, G/L, CO | Cùng ngày chốt, tiền tệ, ledger và tập chứng từ |

Với nhiều tài khoản đối chiếu, special G/L hoặc thay đổi master theo thời gian, phải mở rộng phép kiểm để giải thích từng phạm vi. Một đối chiếu tổng thành công không tự chứng minh mọi khoản chi tiết đi đúng loại tài khoản.

## 10. Khoanh vùng lỗi bằng dữ liệu và nguồn ghi nhận

| Hiện tượng | Điểm cần xem trước |
|---|---|
| Báo tài khoản không tồn tại dù tìm thấy tên trong chart | Company code, chart được gán và phần master còn thiếu |
| Supplier không dùng được tài khoản đối chiếu | Account type của G/L, phần company code của supplier và trạng thái liên quan |
| Công nợ đúng đối tác nhưng vào G/L khác mong đợi | Tài khoản gán trong master, special G/L, quy tắc thay thế và dữ liệu trên chứng từ |
| Chi phí hạch toán được nhưng sai cost center | Đầu vào, nguồn mặc định, hiệu lực và hành vi ứng dụng |
| Không nhập được cost center | Loại tài khoản/category, field status, posting key và ngữ cảnh |
| Tài khoản tự động sai khi nhận hàng | Cấu hình xác định tài khoản, vật tư/định giá, loại giao dịch và tổ chức |
| AP/AR và G/L khác số | Bộ lọc, ngày chốt, tiền tệ, tập đối tác, tài khoản đặc biệt và nguồn dữ liệu |
| FI và CO khác tổng trong báo cáo | Phạm vi chi phí, đối tượng thực/thống kê khi liên quan, phân bổ, ledger và tiền tệ |
| Số dư bằng không nhưng vẫn có khoản mở | Có dòng chưa bù trừ đối ứng nhau; số dư ròng không thay cho trạng thái khoản |
| Đổi master nhưng lịch sử không chuyển tài khoản | Giá trị đã ghi trong chứng từ, giới hạn thay đổi và yêu cầu xử lý chuyển đổi |

Không sửa chênh lệch sổ phụ–G/L bằng một bút toán trực tiếp vào reconciliation account. Cần xác định nguồn, kỳ, đối tượng và cơ chế gây sai, rồi chọn cách sửa được hỗ trợ bảo toàn quan hệ chứng từ.

## 11. Quản lý thay đổi dữ liệu tài khoản đã có phát sinh

Các thuộc tính như loại tài khoản, reconciliation indicator, tiền tệ, open item management hoặc category có thể chịu giới hạn thay đổi. Một số thay đổi cần điều kiện số dư, khoản mở, công cụ chuyển đổi hoặc kế hoạch riêng; không nên áp một điều kiện đơn giản cho mọi phiên bản và mọi thuộc tính.

Trước khi đổi, cần xác định:

- Chứng từ, số dư và giao dịch đang mở nào sử dụng tài khoản.
- Đối tác và quy tắc tự động nào tham chiếu tài khoản.
- Các company code hoặc controlling area bị ảnh hưởng.
- Báo cáo, giao diện và cơ chế đóng kỳ cần cập nhật.
- Cách xử lý dữ liệu lịch sử và kiểm chứng trước/sau.

Thay đổi tên mô tả cũng cần xét người dùng và báo cáo. Nếu bản chất tài khoản đổi, đổi tên có thể khiến lịch sử bị diễn giải sai; cần một quyết định dữ liệu phù hợp thay vì chỉ sửa chữ.

## 12. Bài tập tự đối chiếu

### Đề bài

Trong một company code, supplier A và B cùng dùng reconciliation account AP-T. Không có số dư đầu, thuế, tỷ giá hoặc giao dịch khác. Ghi hóa đơn A là 7 triệu VND và B là 5 triệu VND. Sau đó thanh toán 3 triệu cho A. Chi phí đã được ghi nhận đúng vào các đối tượng CO liên quan.

Một người đối chiếu thấy AP-T dư Có 9 triệu, trong khi A còn phải trả 4 triệu, nên đề nghị ghi thêm 5 triệu vào AP-T để “khớp với A”. Người khác đề nghị tạo một tài khoản chi phí thứ cấp để ghi hóa đơn nhà cung cấp mới và bỏ qua cost center vì tài khoản đã thuộc CO.

Hãy đánh giá hai đề nghị. Nêu ít nhất ba thuộc tính hoặc quan hệ master cần kiểm tra khi một tài khoản chi phí mới chưa ghi sổ được.

### Tự đối chiếu

Sau hóa đơn, tổng phải trả là 7 + 5 = 12 triệu. Sau trả A 3 triệu, A còn 4 triệu và B còn 5 triệu, tổng **9 triệu VND**. AP-T dư Có 9 triệu là phù hợp dữ kiện. Không được so G/L của cả tập với riêng A, và không cần bút toán bổ sung 5 triệu.

Tài khoản chi phí thứ cấp phục vụ các loại dòng nội bộ theo category, không dùng tùy ý thay tài khoản chi phí sơ cấp cho hóa đơn nhà cung cấp. Việc tài khoản liên quan CO không tự xác định đối tượng chịu phí. Phải chọn loại tài khoản/category và cost center, order hoặc đối tượng phù hợp với nghiệp vụ.

Những điểm cần kiểm tra gồm: tài khoản có dữ liệu tại đúng chart/company code không; có bị chặn không; loại tài khoản và category có đúng mục đích không; có đối tượng CO hợp lệ theo thời gian không; field status và posting key có cho hoặc yêu cầu dữ liệu phù hợp không; tiền tệ và kiểm soát thuế có tương thích giao dịch không. Với nguồn MM/SD, kiểm tra thêm quy tắc xác định tài khoản liên quan.

Dữ liệu G/L account có chất lượng phải giữ được liên hệ giữa phân loại tài chính, chi tiết sổ phụ và trách nhiệm quản trị. Cách kiểm chứng đáng tin là theo cùng sự kiện qua tài khoản, đối tác, đối tượng CO và báo cáo, với phạm vi thời gian, tiền tệ và chứng từ rõ ràng.