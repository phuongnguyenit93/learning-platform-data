# Document type, number range và quy tắc đánh số chứng từ

Trong SAP Financial Accounting, **document type** phân loại chứng từ kế toán và tham gia kiểm soát cách ghi nhận; **number range** cung cấp khoảng số để nhận diện chứng từ. Hai đối tượng liên quan chặt chẽ nhưng không có cùng phạm vi cấu hình và không thay thế cho các quy tắc hạch toán.

Một lỗi đánh số có thể chặn cả bút toán thủ công lẫn chứng từ phát sinh từ mua hàng, bán hàng hoặc logistics. Ngược lại, một chứng từ đã có số không tự chứng minh tài khoản, đối tượng chi phí và số tiền đã đúng. Người làm SAP Functional cần kiểm tra cả đường đi cấp số và kết quả kế toán.

Bài học này tập trung vào chứng từ FI thông thường. Các cơ chế chuyên biệt như Contract Accounting (FI-CA), Central Finance hoặc đánh số chính thức theo địa phương cần được kiểm tra theo tài liệu riêng; không lấy một quy tắc của các cơ chế đó áp cho toàn bộ FI.

Sau khi học, bạn có thể:

- Giải thích quan hệ giữa document type, khóa number range và khoảng số thực tế.
- Phân biệt đánh số nội bộ, bên ngoài, theo năm và liên tục qua năm.
- Nhận diện đúng một chứng từ bằng company code, fiscal year và document number.
- Thiết kế khoảng số có đủ dung lượng và lập ma trận kiểm thử.
- Chẩn đoán lỗi thiếu khoảng số, hết số, sai chế độ cấp số hoặc trùng số.
- Đối chiếu số FI với chứng từ nguồn và kiểm tra riêng việc chống ghi trùng nghiệp vụ.

## 1. Đọc đúng các khái niệm trước khi cấu hình

| Khái niệm | Vai trò | Điều không nên suy diễn |
|---|---|---|
| Document type | Phân loại chứng từ và điều khiển một số thuộc tính cấp đầu chứng từ | Không phải tài khoản kế toán hoặc loại giao dịch kho |
| Number range key | Khóa liên kết từ loại chứng từ đến khoảng số | Không phải số chứng từ đã cấp |
| Interval | Giới hạn dưới, trên và điều kiện sử dụng của khoảng số | Không đồng nghĩa toàn bộ số trong khoảng đã có chứng từ |
| Internal number assignment | Hệ thống cấp số theo khoảng nội bộ | Không phải người dùng tùy ý chọn số theo mong muốn |
| External number assignment | Số được nhập hoặc truyền vào từ bên ngoài theo quy tắc cho phép | Không có nghĩa được bỏ kiểm tra giới hạn và tính duy nhất |
| Current number/status | Trạng thái cấp số của khoảng nội bộ | Không phải số lượng chứng từ đã ghi thành công |
| Reference | Thông tin tham chiếu phục vụ đối chiếu nghiệp vụ | Không tự trở thành khóa chính của chứng từ FI |

Trong cùng hệ thống và client, một chứng từ kế toán được nhận diện bằng **company code + document number + fiscal year**. Số chứng từ vật tư dùng khóa nhận diện riêng; số vật tư và số FI thường khác nhau dù cùng phát sinh từ một lần nhập/xuất hàng. [SAP Help: The Document Concept](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/b19bce0a4e5f4256b101ed2be62fa94b.html?ai=true&q=BATCH+NUMBER).

Ví dụ, ba bản ghi sau có thể là ba chứng từ khác nhau:

| Company code | Fiscal year | Document number |
|---|---:|---|
| C100 | 2026 | 9000000041 |
| C200 | 2026 | 9000000041 |
| C100 | 2027 | 9000000041 |

Không thêm document type vào khóa nhận diện để cho phép hai chứng từ trùng bộ ba trên. Hai loại chứng từ khác nhau không tạo ra hai không gian số độc lập nếu chúng cùng dùng một khoảng số trong cùng company code và năm.

Khi gửi lỗi cho nhóm hỗ trợ hoặc nối dữ liệu trong báo cáo, nên truyền đủ company code, fiscal year, document number và môi trường. Trong một kho dữ liệu tổng hợp nhiều hệ thống, cần giữ thêm định danh hệ thống/client để tránh ghép chứng từ từ hai nguồn khác nhau.

## 2. Document type điều khiển điều gì?

### 2.1. Phân loại và phạm vi cấu hình

Các ví dụ loại chứng từ chuẩn thường gặp gồm SA cho bút toán tài khoản G/L, KR cho hóa đơn supplier, KZ cho thanh toán supplier, DR cho hóa đơn customer và DZ cho thanh toán customer. Đây là ví dụ nội dung chuẩn, không phải cam kết rằng mọi ứng dụng hay dự án sẽ dùng đúng các mã đó. Hệ thống có thể có cấu hình và quy tắc xác định loại riêng. [SAP Help: Document Types](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3eb1567cf97543c08087efb0936964e6/7b47d153da7e4308e10000000a174cb4.html).

Với mô hình FI được SAP mô tả, document type được định nghĩa ở cấp client, có gán khóa number range, loại chứng từ đảo và các loại tài khoản được phép. Nếu không khai báo riêng loại đảo, cơ chế chuẩn dùng lại loại của chứng từ gốc. Posting key nằm ở cấp dòng, kiểm soát loại tài khoản và chiều Nợ/Có; nó không cùng vai trò với document type. [SAP Learning: Header and Line Items of FI Documents](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/configuring-the-header-and-line-items-of-financial-accounting-fi-documents).

Do phạm vi dùng chung, đổi một loại đang được nhiều company code sử dụng có thể ảnh hưởng rộng hơn một ca kiểm thử. Trước khi thay đổi, lập danh sách nơi dùng loại đó: bút toán thủ công, thanh toán tự động, giao dịch tích hợp và các thiết lập xác định loại chứng từ.

### 2.2. Phân biệt loại chứng từ với điều kiện hạch toán

Giả sử một loại tùy chỉnh ZG chỉ dành cho bút toán G/L. Khi người dùng nhập dòng supplier và nhận lỗi loại tài khoản không được phép, mở rộng number range sẽ không giải quyết điều kiện đó. Cần kiểm tra lựa chọn loại chứng từ và thiết kế nghiệp vụ.

Tương tự, việc một loại cho phép tài khoản G/L không bảo đảm mọi tài khoản G/L đều ghi được. Tài khoản còn phải hợp lệ tại company code, kỳ phải mở và các trường cần thiết phải đáp ứng quy tắc của giao dịch. Document type là một lớp kiểm soát trong nhiều lớp.

Bảng sau giúp định vị đối tượng cần điều tra:

| Câu hỏi | Đối tượng kiểm tra ưu tiên |
|---|---|
| Đây là nhóm nghiệp vụ gì và dùng loại nào? | Loại chứng từ trên đầu chứng từ và quy tắc xác định từ nguồn |
| Chứng từ có được phép chứa dòng supplier/customer/G/L không? | Loại tài khoản được phép của document type |
| Dòng đang là Nợ hay Có? | Chỉ báo Nợ/Có hoặc posting key của dòng theo giao diện |
| Số FI được lấy từ đâu? | Khóa number range gán cho loại chứng từ và khoảng số tương ứng |
| Vì sao không ghi vào tài khoản/đối tượng chi phí này? | Dữ liệu tài khoản, field status, đối tượng và cấu hình liên quan |
| Vì sao chứng từ đảo dùng loại khác? | Cấu hình loại đảo và quy trình đảo thực tế |

Không chọn một loại khác chỉ để vượt qua thông báo lỗi. Nếu người dùng đổi từ loại hóa đơn sang một loại chung rồi ghi được, vẫn cần kiểm tra phân loại, kiểm soát và đường đi nghiệp vụ có còn đúng thiết kế hay không.

## 3. Từ khóa number range đến khoảng số thực tế

### 3.1. Một khóa chưa đủ xác định khoảng số

Có thể hình dung đường xác định trong phạm vi bài:

```text
Document type trên chứng từ
        ↓ khóa number range được gán
Company code + điều kiện năm tài chính
        ↓
Khoảng số hợp lệ: From / To / Internal hoặc External
        ↓
Kiểm tra hoặc cấp document number
```

Khoảng số FI được duy trì theo company code và có thể xác định theo năm. Các khoảng trong cùng phạm vi áp dụng không được chồng lấn. FI cũng hỗ trợ khoảng số chữ-số cho đánh số bên ngoài. [SAP Help: Defining Number Ranges](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/a71fd35339874308e10000000a174cb4.html).

Ví dụ giả định:

| Company code | Khóa | Năm áp dụng | From | To | Chế độ |
|---|---|---:|---|---|---|
| C100 | 90 | 2026 | 9000000001 | 9000001000 | Nội bộ |
| C100 | 91 | 2026 | 9100000001 | 9100000100 | Bên ngoài |
| C200 | 90 | 2026 | 9000000001 | 9000001000 | Nội bộ |

Khóa 90 được dùng ở cả C100 và C200, nhưng hai dòng có trạng thái cấp số độc lập. Việc cùng dùng khóa 90 không yêu cầu hai company code có cùng current number.

Hai dòng C100/90/2026 và C100/91/2026 không chồng lấn. Nếu tạo một khóa khác ở C100/2026 với From 9000000500 và To 9000001500, khoảng đề xuất giao nhau với khoảng 90. Đổi tên khóa không loại bỏ sự chồng lấn về số.

### 3.2. Đánh số nội bộ và bên ngoài

Với đánh số nội bộ, SAP quản lý trạng thái cấp số và lấy số tiếp theo trong khoảng. Với đánh số bên ngoài, người dùng hoặc hệ thống gửi số vào; không dùng current number như một chuỗi nội bộ. Một khoảng có thể phục vụ nhiều document type. [SAP Learning: Explaining Document Types in Financial Accounting](https://learning.sap.com/courses/customizing-financial-document-control/explaining-document-types-in-financial-accounting).

Nếu ZG và ZH cùng gán khóa 90, một chuỗi kiểm thử đơn giản có thể như sau:

| Thứ tự ghi thành công trong ca kiểm soát | Document type | Số FI |
|---:|---|---|
| 1 | ZG | 9000000041 |
| 2 | ZH | 9000000042 |
| 3 | ZG | 9000000043 |

Không chờ ZH có một chuỗi riêng bắt đầu lại từ đầu. Khi báo cáo chỉ lọc ZG, số 9000000042 sẽ không hiện vì thuộc ZH; đó chưa phải bằng chứng thiếu chứng từ trong toàn bộ khoảng.

Với chế độ bên ngoài, giả sử ZE gán khóa 91 của C100/2026. Số 9100000012 được truyền vào phải nằm trong khoảng và chưa được dùng cho cùng khóa nhận diện FI. Số 9200000012 nằm ngoài khoảng đã khai báo không trở nên hợp lệ chỉ vì nó có cùng độ dài.

Một số hóa đơn supplier như INV-2026-008 thường phù hợp với trường tham chiếu hơn là tự ép vào trường document number. Quyết định có dùng đánh số FI bên ngoài phải xuất phát từ thiết kế giao diện, tính duy nhất và cơ chế cấp số đã thống nhất.

### 3.3. Duy nhất số FI và chống trùng nghiệp vụ là hai kiểm soát khác nhau

Giả sử một giao diện gửi cùng một hóa đơn hai lần vào loại đánh số nội bộ. Hai lần xử lý có thể được cấp hai số FI khác nhau nếu không có kiểm soát chống ghi trùng phù hợp. Tính duy nhất của document number không tự chứng minh hóa đơn chỉ được ghi một lần.

Ở chiều ngược lại, một yêu cầu bên ngoài gửi lại cùng số FI đã tồn tại có thể bị chặn trùng số. Người xử lý vẫn phải kiểm tra chứng từ đã có có đúng là giao dịch ban đầu hay là một giao dịch khác vô tình dùng chung số.

Vì vậy, hồ sơ tích hợp nên giữ tối thiểu:

- ID nghiệp vụ nguồn và ID yêu cầu/thông điệp.
- Company code, fiscal year, loại chứng từ và số FI trả về.
- Trạng thái yêu cầu, thời điểm xử lý và trạng thái chứng từ đã ghi.
- Quy tắc tra cứu kết quả cũ khi có gửi lại hoặc mất phản hồi.

Không đổi số gửi vào chỉ để vượt lỗi trùng mà chưa đối chiếu chứng từ đã có. Cách làm đó có thể biến một lần gửi lại thành hai khoản công nợ độc lập.

## 4. Năm tài chính và quy tắc bắt đầu lại số

### 4.1. Khoảng theo năm và khoảng dùng liên tục

Với khoảng nội bộ theo từng năm, năm mới dùng dòng khoảng tương ứng và có thể bắt đầu lại từ giới hạn dưới. Nếu muốn tiếp tục chuỗi qua năm, có thể dùng giới hạn năm xa trong tương lai, ví dụ 9999, theo cơ chế cấu hình được hỗ trợ. Đánh số bên ngoài có tính duy nhất gắn với năm tài chính; không áp current number của khoảng nội bộ cho nó. [SAP Help: Validity Period for the Document Number Interval](https://help.sap.com/docs/sap_s4hana_cloud/0fa84c9d9c634132b7c4abb9ffdd8f06/3e60d7531a4d424de10000000a174cb4.html?local=en-us).

| Thiết kế | Kỳ vọng khi đổi năm | Điểm phải kiểm tra |
|---|---|---|
| Nội bộ theo năm | Dùng khoảng của năm mới; có thể lặp phần số của năm trước | Dòng năm mới tồn tại, dung lượng và giới hạn đúng |
| Nội bộ liên tục | Tiếp tục trạng thái của khoảng còn hiệu lực | Đủ dung lượng cho nhiều năm, không tự đặt lại status |
| Bên ngoài | Kiểm tra số được cung cấp trong phạm vi áp dụng | Tính duy nhất đúng company code/năm và quy tắc giao diện |

Tạo khoảng cho năm mới không đồng nghĩa kỳ đã mở. Mở kỳ cũng không tự tạo khoảng số thiếu. Hai điều kiện cần được xác minh riêng khi chuẩn bị hoạt động đầu năm.

### 4.2. Đừng dùng document date để đoán năm cấp số

Document date phản ánh ngày trên chứng từ gốc; posting date gắn với ghi nhận sổ và kỳ. Ngày nhập hệ thống có thể khác cả hai. [SAP Help: Entering Document Headers](https://help.sap.com/docs/SAP_ERP/34e83d3c59844048bb8289f00ce23ddd/fe4ad953189a424de10000000a174cb4.html?q=account+field+status+group&version=6.17.latest).

Khi xác định năm cần khoảng số, phải kiểm tra fiscal year thực tế của bút toán theo posting date và fiscal year variant đang áp dụng. Không mặc định mọi company code có năm tài chính trùng năm dương lịch.

Ví dụ, C100 trong ca học dùng năm tài chính theo năm dương lịch. Hóa đơn mang document date 28/12/2026 nhưng được ghi với posting date 05/01/2027 thì cần kiểm tra điều kiện cấp số của năm 2027. Nếu sửa document date về 2026 nhưng posting date vẫn ở 2027, chưa giải quyết nguyên nhân thiếu khoảng của năm ghi sổ.

Đổi posting date chỉ để “đi qua lỗi number range” còn làm thay đổi kỳ kế toán của nghiệp vụ. Cần sửa đúng điều kiện cấu hình hoặc làm rõ quyết định kỳ ghi nhận, thay vì dùng ngày sai để tránh thông báo.

## 5. Thiết kế và duy trì khoảng số có kiểm soát

### 5.1. Chọn dùng chung hay tách khoảng số

Không cần tạo một khoảng riêng cho mọi loại chứng từ. Quyết định nên dựa vào yêu cầu truy vết, dung lượng, quản lý vận hành và thiết kế nghiệp vụ.

| Phương án | Điểm thuận lợi | Điều cần quản lý |
|---|---|---|
| Nhiều loại dùng chung khoảng | Ít khoảng phải duy trì; cùng quản lý dung lượng | Chuỗi xen kẽ; báo cáo một loại sẽ không thấy toàn bộ số |
| Tách khoảng theo nhóm loại | Dễ khoanh vùng nhóm nghiệp vụ bằng cấu hình | Nhiều khoảng cần chuẩn bị theo company code/năm |
| Dành khoảng cho giao diện ngoài | Rõ trách nhiệm cấp số và hợp đồng giao diện | Trùng ID nguồn, gửi lại, xung đột giữa các nguồn |
| Tách theo từng company code | Phù hợp phạm vi cấu hình khoảng FI | Cùng phần số có thể xuất hiện ở nhiều company code |

Tiền tố số là một quy ước thiết kế nếu doanh nghiệp lựa chọn. Khi phân tích dữ liệu, vẫn đọc document type thực tế và company code/fiscal year; không suy loại chứng từ chỉ từ chữ số đầu.

Cần thống nhất cả đường đảo. Nếu loại gốc đi vào khoảng nội bộ nhưng loại đảo được gán một khoảng bên ngoài mà quy trình không cung cấp số, cấu hình có thể không đáp ứng ca đảo. Hãy kiểm thử loại và chế độ cấp số của chứng từ đảo bằng chính ứng dụng/quy trình được dùng.

### 5.2. Tính dung lượng bằng số chứng từ, không bằng số dòng

Với một khoảng số nguyên dùng liên tiếp:

```text
Dung lượng = To − From + 1
Nhu cầu thiết kế = Tổng chứng từ dự báo dùng chung khoảng × hệ số dự phòng
```

Ví dụ thiết kế độc lập, không phải khoảng nhỏ của ca kiểm thử ở phần sau:

| Nguồn chứng từ dự báo trong một năm | Số chứng từ |
|---|---:|
| Bút toán thủ công | 220.000 |
| Chứng từ từ giao diện được thiết kế dùng cùng khoảng | 100.000 |
| Chứng từ đảo | 30.000 |
| Các quy trình còn lại dùng khoảng | 50.000 |
| Tổng | 400.000 |

Dự phòng 25% cho ca thiết kế này:

```text
400.000 × 1,25 = 500.000 số
```

Khoảng 9000000001–9000500000 có dung lượng:

```text
9.000.500.000 − 9.000.000.001 + 1 = 500.000 số
```

Mức 25% là giả định kế hoạch của ví dụ, không phải tỷ lệ SAP bắt buộc. Nếu dùng khoảng liên tục qua nhiều năm, cần dự báo cho thời gian sử dụng phù hợp thay vì chỉ một năm. Nếu có các loại dùng chung khoảng, phải cộng toàn bộ nhu cầu đó.

Một chứng từ có 50 dòng không mặc nhiên tiêu thụ 50 số FI. Ngược lại, một yêu cầu nghiệp vụ có thể tạo nhiều chứng từ FI theo tổ chức hoặc quy trình. Khi ước lượng, xác định số chứng từ kế toán thực sự phát sinh, kể cả đảo và các chứng từ liên quan thuộc cùng khoảng.

Current number không phải bộ đếm tổng số bút toán thành công. Dùng trạng thái để theo dõi sức chứa theo cơ chế cấp số; dùng danh sách chứng từ và báo cáo phù hợp để đếm giao dịch thực tế.

### 5.3. Trình tự cấu hình và xác minh

Thực hiện trong môi trường được phân quyền và theo quy trình thay đổi của dự án:

1. **Chốt yêu cầu:** nhóm nghiệp vụ, company code, năm tài chính, nội bộ/bên ngoài, dùng chung hay tách và cách đảo.
2. **Kiểm tra nơi dùng hiện có:** xác định loại chứng từ và khoảng đã sử dụng; tránh đổi cấu hình dùng chung chỉ vì một ca riêng.
3. **Chuẩn bị interval:** kiểm tra khóa, company code, năm hiệu lực, From/To và cờ External.
4. **Kiểm tra gán loại:** document type dùng đúng khóa number range; các loại tài khoản và loại đảo phù hợp thiết kế.
5. **Xác minh tại hệ thống đích:** đọc lại giá trị và chạy ca; không coi việc lưu ở nguồn là bằng chứng cấu hình đã đủ ở đích.
6. **Ghi bằng chứng:** giá trị cấu hình, trạng thái trước/sau ca, chứng từ sinh ra và kết quả hạch toán.

Trong môi trường on-premise/Private Edition có công cụ tương ứng, OBA7 là điểm cấu hình document type; FBN1 dùng duy trì khoảng số chứng từ entry view. Đây là tên công cụ của môi trường đó, không phải hướng dẫn nhập transaction code vào mọi hệ thống Public Edition. [Document Types and Number Range Objects](https://help.sap.com/docs/SUPPORT_CONTENT/fiaccounting/3361880806.html?locale=en-US), [Define Document Number Ranges for Entry View](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/6ce333200159404793eb5784647ca0df/d9a2f50b951c47b7afb9aa4d2ff68304.html?locale=en-US).

Với Public Edition, tìm hoạt động tương ứng trong configuration environment và kiểm tra quyền. Tài liệu SAP nêu hoạt động Define Document Number Ranges, ID 101702, gồm lựa chọn company code và duy trì interval. Chỉ thực hiện những khả năng được cung cấp trong phiên bản/phạm vi thực tế. [Defining Number Range Number](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4603118feda9495892abadbe8f8c3d14/6e688ada79644517aa5767c7a684e591.html?locale=en-US).

Không mặc định cấu hình loại chứng từ, nội dung interval và trạng thái cấp số đều được triển khai giống nhau. Hồ sơ thay đổi phải xác định thứ gì được vận chuyển, thứ gì cần duy trì tại đích và cách giữ trạng thái đang dùng. Tuyệt đối không lấy current number của môi trường test làm giá trị phải sao chép sang production.

## 6. Ca thực hành: dùng chung khoảng, đảo chứng từ và chuyển năm

### 6.1. Dữ kiện cấu hình

Toàn bộ mã, số và tên tài khoản sau là dữ liệu giả định phục vụ học tập, không phải mặc định SAP.

Ca dùng năm tài chính trùng năm dương lịch. Kỳ kế toán, quyền, tài khoản và đối tượng chi phí cần thiết đều hợp lệ. Không có xử lý song song, buffer hay lần cấp số thất bại trong chuỗi kiểm thử được mô tả.

Các loại ZG, ZH và ZR đều cho phép các dòng G/L cần dùng và cùng gán number range 90. Loại đảo của ZG được cấu hình là ZR.

| Company code | Khóa | Fiscal year | From | To | Chế độ | Trạng thái trước ca |
|---|---|---:|---|---|---|---|
| C100 | 90 | 2026 | 9000000001 | 9000001000 | Nội bộ | Số cuối đã cấp: 9000000040 |
| C200 | 90 | 2026 | 9000000001 | 9000001000 | Nội bộ | Số cuối đã cấp: 9000000008 |
| C100 | 90 | 2027 | Chưa có interval | Chưa có interval | Dự kiến nội bộ | Chưa chuẩn bị |

Ngoài ra, C100 có loại ZE gán khoảng 91 đánh số bên ngoài cho năm 2026, từ 9100000001 đến 9100000100. Số 9100000007 đã được dùng cho một chứng từ trong C100/2026; số 9100000012 chưa được dùng.

### 6.2. Đề bài trước khi xem kết quả

Thực hiện hoặc dự đoán các trường hợp độc lập theo trình tự sau:

1. Tại C100/2026, ghi chứng từ A loại ZG: Nợ chi phí thuê kho 12.000.000 VND, Có chi phí phải trả 12.000.000 VND.
2. Vẫn tại C100/2026, ghi chứng từ B loại ZH: Nợ chi phí quản lý 6.000.000 VND, Có chi phí bán hàng 6.000.000 VND theo hồ sơ phân loại lại đã được duyệt.
3. Đảo chứng từ A bằng quy trình đảo thông thường, dùng đúng đối tượng và số tiền; ca không dùng negative posting.
4. Tại C200/2026, ghi một chứng từ hợp lệ loại ZG.
5. Tại C100, thử ghi với posting date 05/01/2027, loại ZG, khi interval năm 2027 còn thiếu.
6. Sau khi bổ sung đúng interval 2027 theo thiết kế bắt đầu lại từ 9000000001, ghi lại bước chưa thành công.
7. Với ZE tại C100/2026, thử lần lượt số bên ngoài 9100000012, 9100000007 và 9200000012.

Cần ghi lại số FI đầy đủ cùng company code/fiscal year, loại chứng từ và kết quả ghi sổ. Không thử lặp bút toán đã thành công chỉ vì chưa thấy phản hồi trên một màn hình khác.

### 6.3. Kết quả mong đợi về cấp số

Trong điều kiện kiểm thử đã cố định:

| Bước | Kết quả mong đợi |
|---|---|
| A tại C100/2026 | ZG, số 9000000041 |
| B tại C100/2026 | ZH, số 9000000042 vì dùng chung khoảng 90 |
| Đảo A | ZR, số mới 9000000043; có liên kết với A |
| ZG tại C200/2026 | Số 9000000009; không tiếp tục số cuối của C100 |
| Thử C100/2027 khi thiếu interval | Không ghi được vì điều kiện khoảng số chưa đủ theo dữ kiện ca |
| Ghi C100/2027 sau khi chuẩn bị | Số đầu 9000000001 trong interval mới chưa từng cấp |
| ZE với 9100000012 | Đạt điều kiện khoảng số và chưa trùng; ghi được nếu các điều kiện nghiệp vụ khác đều hợp lệ |
| ZE với 9100000007 | Bị chặn vì số đã tồn tại trong cùng C100/2026 |
| ZE với 9200000012 | Bị chặn vì ngoài khoảng 91 đã khai báo |

Số 9000000001 của C100/2027 không trùng khóa FI với chứng từ có cùng phần số tại C100/2026. Tuy nhiên, một báo cáo chỉ nối bằng document number sẽ ghép sai hai năm. Đây là lỗi thiết kế đối chiếu dữ liệu, không phải lỗi cấp số của hệ thống.

Sau ba bước A, B và đảo A, trạng thái khoảng C100/90/2026 trong mô hình là 9000000043. Số còn có thể cấp từ đó đến To:

```text
9.000.001.000 − 9.000.000.043 = 957 số
```

Không tính lại thành 1.000 số khi đảo A. Chứng từ gốc và chứng từ đảo vẫn có dấu vết, mỗi chứng từ có số riêng. Số của A không trở thành số trống để cấp cho nghiệp vụ khác.

### 6.4. Kết quả mong đợi về bút toán

| Chứng từ | Nợ | Có | Số tiền |
|---|---|---|---:|
| A – ZG | Chi phí thuê kho | Chi phí phải trả | 12.000.000 VND |
| B – ZH | Chi phí quản lý | Chi phí bán hàng | 6.000.000 VND |
| Đảo A – ZR | Chi phí phải trả | Chi phí thuê kho | 12.000.000 VND |

Chỉ xét ba chứng từ này:

- A và chứng từ đảo A triệt tiêu tác động của nhau trên các tài khoản, đối tượng liên quan trong giả định ca.
- B chuyển 6.000.000 VND giữa hai nhóm chi phí; không làm tăng tổng chi phí của ba bút toán.
- Tổng phát sinh Nợ là 30.000.000 VND và tổng phát sinh Có là 30.000.000 VND.
- Có ba chứng từ FI, không phải hai vì một chứng từ đã đảo; cũng không phải sáu vì mỗi chứng từ có hai dòng.

Nếu số FI đúng nhưng chứng từ đảo ghi sai cost center hoặc thiếu đối tượng cần đối chiếu, ca vẫn chưa đạt. Cần kiểm tra tài khoản, lượng tiền, đối tượng chi phí và liên kết đảo, không chỉ số đầu chứng từ.

### 6.5. Điều kiện đóng ca

Ca đạt khi:

1. Gán document type và number range đúng với cấu hình đã duyệt.
2. Số FI của từng bước phù hợp phạm vi company code/năm và chế độ cấp số.
3. Chứng từ gốc, chứng từ phân loại lại và chứng từ đảo có bút toán, đối tượng và liên kết đúng.
4. Các ca trùng số, ngoài khoảng và thiếu năm bị chặn như kỳ vọng; không tạo bút toán ngoài dự kiến.
5. Bước ghi năm mới thành công sau khi chuẩn bị đúng interval, trong khi không làm thay đổi số cũ.
6. Hồ sơ lưu được bằng chứng trước/sau và không có bút toán trùng do chạy lại.

## 7. Đối chiếu số FI với chứng từ từ mua hàng, bán hàng và logistics

Một luồng nghiệp vụ có thể có nhiều định danh. Bảng sau là ví dụ minh họa độc lập, không sử dụng khoảng số của ca ZG ở phần trên:

| Đối tượng | Số minh họa | Mục đích truy vết |
|---|---|---|
| Purchase order | 4500000123 | Yêu cầu mua đã đặt với supplier |
| Material document | 5000000456, năm chứng từ 2026 | Lần nhận hoặc dịch chuyển vật tư |
| Chứng từ FI phát sinh từ movement | C100/2026/5100000789 | Tác động kế toán của nghiệp vụ có định giá |
| Hóa đơn nguồn | Tham chiếu supplier INV-2026-088 | Đối chiếu hóa đơn thương mại nhận được |

Không tìm chứng từ FI bằng cách thay một chữ số đầu của material document. Dùng liên kết chứng từ, lịch sử nghiệp vụ hoặc thông tin tham chiếu được hệ thống cung cấp, rồi đọc company code/fiscal year/số FI thực tế.

Tương tự, số billing trong bán hàng và số FI phản ánh công nợ/doanh thu là hai định danh cần được nối bằng quan hệ nguồn. Nếu billing chưa chuyển được sang kế toán vì thiếu khoảng số FI, kiểm tra trạng thái và log của bước kế toán. Không tạo billing mới trước khi xác định tài liệu nguồn cũ đã có tác động gì.

Khi lỗi number range xuất hiện trong một luồng tích hợp, cần xác định:

- Loại chứng từ FI thực tế được xác định từ giao dịch nguồn.
- Company code và fiscal year của bút toán sẽ phát sinh.
- Khoảng số FI của loại đó và trạng thái tại chính hệ thống đang xử lý.
- Chứng từ nguồn đã tồn tại hay chưa và FI đã ghi hay chưa.
- Cách xử lý lại bước lỗi để không sinh nghiệp vụ nguồn hoặc hạch toán trùng.

Không mặc định mọi ứng dụng có cùng hành vi khi một bước kế toán lỗi. Có luồng dừng toàn bộ giao dịch, có luồng giữ tài liệu nguồn chờ xử lý tiếp; đọc trạng thái và hướng dẫn của ứng dụng cụ thể trước khi chạy lại.

Số FI nội bộ cũng không tự đồng nghĩa số hóa đơn chính thức. SAP có các cơ chế official document numbering với cấu hình riêng theo phạm vi địa phương và nghiệp vụ. Khi có yêu cầu đánh số pháp định, phải xác định đúng cơ chế áp dụng thay vì sửa khoảng FI để mô phỏng một quy tắc chưa được làm rõ. [SAP Help: Official Document Numbering](https://help.sap.com/docs/SAP_S4HANA_CLOUD/88520ff2932b479090ed3b7b116b2e91/3e2a86612f3b4144bfa50351f9a5ff9c.html?locale=en-US).

## 8. Chẩn đoán lỗi theo chuỗi xác định số

### 8.1. Bắt đầu bằng bộ khóa và thông báo thực tế

Khi nhận thông báo liên quan number range, hãy lấy:

```text
Hệ thống/client:
Ứng dụng hoặc giao diện:
Company code:
Posting date và fiscal year thực tế:
Document type thực tế:
Number range key:
Internal/External:
Số bên ngoài được gửi, nếu có:
Thông báo đầy đủ:
Chứng từ nguồn và trạng thái:
Kết quả kiểm tra FI đã tồn tại hay chưa:
```

Thứ tự kiểm tra thực dụng là loại chứng từ → khóa khoảng → company code/năm → interval và chế độ → số/trạng thái → kết quả ghi sổ. Nếu loại chứng từ được xác định sai từ nguồn, tạo thêm khoảng cho loại sai có thể khiến giao dịch ghi được nhưng không đáp ứng thiết kế.

### 8.2. Ma trận lỗi thường gặp

| Hiện tượng | Giả thuyết ưu tiên | Bằng chứng cần kiểm tra | Hướng xử lý |
|---|---|---|---|
| Năm trước ghi được, đầu năm mới bị chặn | Thiếu interval áp dụng cho năm ghi sổ mới | Posting date, fiscal year variant, dòng interval của năm cần dùng | Chuẩn bị đúng interval và giữ nguyên điều kiện kế toán đúng |
| C100 ghi được nhưng C200 lỗi | Chưa duy trì hoặc sai interval tại C200 | Cùng loại/khóa nhưng company code khác | Sửa phạm vi C200 theo thiết kế |
| Chỉ một loại bị lỗi | Gán sai khóa hoặc chế độ cấp số không phù hợp | Loại thực tế và cấu hình gán | Sửa lựa chọn/xác định loại hoặc gán có căn cứ |
| Nội bộ báo không thể cấp tiếp | Khoảng đã hết hoặc trạng thái bất thường | From/To, status, log và số đã dùng | Lập phương án tăng sức chứa/đổi thiết kế có kiểm soát |
| Số bên ngoài bị từ chối | Ngoài khoảng, trùng hoặc không đúng chế độ | Số nhận được, cờ External, bộ khóa FI | Sửa mapping hoặc yêu cầu theo đúng giao diện |
| Nhiều số không xuất hiện trong danh sách một loại | Khoảng dùng chung, bộ lọc hoặc gap thực sự | Danh sách toàn khoảng và phạm vi tìm kiếm | Mở rộng đối chiếu trước khi kết luận mất số |
| Giao diện gửi lại sau mất phản hồi | Lần trước có thể đã ghi FI | ID nguồn, trạng thái request và chứng từ FI hiện có | Tra cứu và đối chiếu trước khi tạo lại |
| Loại chứng từ đúng nhưng dòng không được phép | Loại tài khoản bị giới hạn | Dòng nghiệp vụ và account types allowed | Xác nhận thiết kế loại chứng từ; không sửa khoảng số |
| Mở khoảng xong vẫn lỗi | Còn điều kiện khác hoặc sửa sai nơi | Hệ thống đích, thông báo mới, tài khoản/kỳ/quyền | Điều tra thông báo mới thay vì tiếp tục đổi số |

“Number range không đúng” là nhãn quá rộng. Một phiếu lỗi cần nói rõ interval nào thiếu, ở company code/năm nào, hay số nào trùng với chứng từ nào.

### 8.3. Không lùi trạng thái cấp số để tái sử dụng số

Nếu khoảng nội bộ gần hết, không sửa current number về số nhỏ hơn chỉ vì danh sách lọc không thấy các số đó. Một số có thể đã dùng bởi loại khác cùng khoảng hoặc có tình trạng kỹ thuật cần điều tra. Lùi trạng thái còn làm tăng nguy cơ va chạm với chứng từ đã tồn tại.

Phương án xử lý sức chứa cần xem toàn bộ khoảng và nơi dùng: còn khoảng trống không chồng lấn để mở rộng không, giới hạn trường có đáp ứng không, hay cần một thiết kế mới cho các chứng từ tiếp theo. Thực hiện theo công cụ được hỗ trợ và quy trình thay đổi, kèm kiểm thử các loại cùng sử dụng khoảng.

Không sửa trực tiếp bảng kỹ thuật để ép cấp số. Các tên như RF_BELEG, BLART hoặc BELNR hữu ích để nhận diện đối tượng trong hồ sơ hỗ trợ; chúng không phải lời mời bỏ qua chức năng cấu hình hay cập nhật trực tiếp dữ liệu.

## 9. Khoảng trống số và giới hạn của việc kiểm tra bằng dãy số

### 9.1. Phân biệt không thấy số với mất chứng từ

Giả sử báo cáo loại ZG hiển thị 9000000041 và 9000000043. Trước khi gọi số 9000000042 là thiếu, hãy kiểm tra liệu nó thuộc ZH dùng chung khoảng hay không. Cũng kiểm tra company code, năm, trạng thái, bộ lọc quyền và phạm vi báo cáo.

Trường hợp không có chứng từ trong toàn bộ phạm vi vẫn cần phân tích kỹ thuật. SAP có tài liệu về gap FI do các tình huống như update termination hoặc buffering. Do đó, không thể cam kết mọi lần số tăng đều tương đương một chứng từ đã ghi thành công, cũng không thể quy mọi khoảng trống thành xóa chứng từ. [SAP Support: Number Range Gaps](https://help.sap.com/docs/SUPPORT_CONTENT/fiaccounting/3361878920.html).

Một quy trình đối chiếu nên ghi:

1. Khoảng số, company code và fiscal year đang kiểm tra.
2. Bộ lọc và quyền truy cập đã dùng để tìm chứng từ.
3. Các document type cùng dùng khoảng.
4. Các số thực sự chưa giải thích được sau khi mở đủ phạm vi.
5. Log vận hành và thay đổi cấu hình có liên quan.
6. Kết luận của nhóm chịu trách nhiệm cùng bằng chứng hỗ trợ.

Đừng ghi một bút toán giả chỉ để lấp số trống. Bút toán cần phản ánh nghiệp vụ có thật và được phê duyệt. Nếu cần giải thích gap cho báo cáo kiểm soát, dùng cơ chế phù hợp với hệ thống và phạm vi pháp định áp dụng.

### 9.2. Thứ tự số không thay cho thứ tự nghiệp vụ

Một người có thể ghi hôm nay với posting date thuộc kỳ trước được phép. Vì vậy, không mặc định số FI lớn hơn luôn có posting date muộn hơn. Muốn sắp xếp theo kỳ kế toán, dùng posting date/fiscal year/period; muốn điều tra thứ tự xử lý, dùng ngày giờ nhập và log phù hợp.

Yêu cầu tuần tự theo ngày hoặc số chính thức của một địa phương có thể có kiểm soát bổ sung. Không suy từ khả năng kỹ thuật FI thông thường rằng mọi yêu cầu đánh số pháp định đều đã được đáp ứng.

### 9.3. Hủy, đảo và xóa nháp không phải cùng một tình trạng

Một chứng từ đã ghi rồi đảo vẫn cần được truy vết cùng chứng từ đảo. Nó không biến mất khỏi lịch sử chỉ vì tác động ròng bằng không.

Với nháp, parked document và các quy trình có bước cấp số riêng, kiểm tra hành vi cụ thể của ứng dụng. Không áp quy tắc “chỉ khi ghi sổ mới có bất kỳ số nào” cho tất cả đối tượng và trạng thái. Khi phân tích gap, ghi rõ loại định danh đang nhìn thấy là FI đã ghi, parked document, nháp hay số của một đối tượng nguồn.

## 10. Ma trận kiểm thử tối thiểu cho thiết kế đánh số

Không cần tạo hàng trăm chứng từ để xác nhận các quy tắc cơ bản. Chọn ca đủ chứng minh từng nhánh và dùng môi trường kiểm thử có kiểm soát.

| Ca | Nội dung kiểm tra | Bằng chứng đạt |
|---|---|---|
| Nội bộ cơ bản | Ghi một chứng từ hợp lệ | Có FI đúng loại, company code/năm, trong interval |
| Dùng chung khoảng | Xen kẽ hai loại cùng khóa | Cả hai dùng đúng chuỗi trong điều kiện ca; không có chuỗi riêng giả định |
| Company code khác | Cùng khóa nhưng ở company code thứ hai | Dùng interval và status đúng phạm vi thứ hai |
| Chuyển năm | Ghi vào năm mới với dữ kiện kế toán đúng | Dùng năm cần thiết, cấp số theo thiết kế |
| Khoảng liên tục | Ca qua năm trên cấu hình liên tục được thiết kế | Không tự bắt đầu lại như khoảng năm |
| Bên ngoài hợp lệ | Truyền một số chưa dùng, trong khoảng | Ghi được và giữ đúng mapping được hỗ trợ |
| Bên ngoài trùng | Gửi lại số đã có | Không tạo chứng từ trùng bộ khóa; có thông báo/kết quả rõ |
| Bên ngoài ngoài khoảng | Gửi số ngoài giới hạn | Bị chặn trước kết quả ghi sổ ngoài dự kiến |
| Đảo | Đảo một chứng từ kiểm thử | Đúng loại đảo, số mới, liên kết và tác động kế toán |
| Tích hợp | Tạo từ một luồng nguồn có định giá/kế toán | Đúng loại FI được xác định, có liên kết nguồn |
| Phân quyền | Thao tác duy trì bởi người dùng phù hợp | Chỉ người có quyền được sửa cấu hình theo quy trình |
| Gần hết số | Mô phỏng trong khoảng thử riêng, có kiểm soát | Phát hiện được giới hạn và ghi nhận hành vi cần xử lý |

Không đẩy trạng thái production đến sát giới hạn để thử ca hết số. Khoảng thử nhỏ ở môi trường kiểm thử giúp xác nhận hành vi mà không tiêu thụ số vận hành thực tế.

Với mỗi ca, lưu cả **bằng chứng cấp số** và **bằng chứng hạch toán**. Một ma trận chỉ chụp màn hình số FI sẽ bỏ sót trường hợp chứng từ được phân loại hoặc ghi tài khoản sai.

## 11. Bài tập tự thực hành

Các bài tập độc lập. Mọi mã và khoảng số dưới đây là giả định; không cộng dồn với ca ở phần 6.

### Bài 1: Khóa nhận diện

Danh sách có:

| Company code | Fiscal year | Document number | Document type |
|---|---:|---|---|
| C100 | 2026 | 9000000008 | ZG |
| C100 | 2027 | 9000000008 | ZG |
| C200 | 2026 | 9000000008 | ZG |

Một người nói có ba bản ghi trùng số và đề nghị đổi hai số FI. Bạn sẽ giải thích như thế nào? Nếu tổng hợp dữ liệu nhiều hệ thống, cần giữ thêm thông tin gì?

### Bài 2: Dùng chung khoảng

Tại C100/2026, ZG và ZH cùng dùng khoảng nội bộ 90. Số cuối là 9000000100. Không có xử lý khác hoặc lần cấp số thất bại. Ghi thành công theo thứ tự ZH, ZG, ZH.

Xác định số của từng chứng từ. Nếu báo cáo chỉ lọc ZG, việc không thấy hai số còn lại có chứng minh gap không?

### Bài 3: Dung lượng

Khoảng nội bộ từ 9300000001 đến 9300010000 có số cuối đã cấp 9300008750. Trong mô hình không có số được giữ lại hoặc xử lý đang chờ.

Tính dung lượng toàn khoảng, số còn có thể cấp và số ngày sử dụng còn lại nếu nhu cầu là 250 chứng từ/ngày. Giả sử mọi chứng từ đều dùng khoảng này.

### Bài 4: Trùng số và trùng nghiệp vụ

Giao diện đánh số nội bộ nhận hai lần cùng ID hóa đơn nguồn INV-A88. Hệ thống trả hai số FI khác nhau.

Điều gì đã được bảo đảm bởi cơ chế cấp số nội bộ, và điều gì chưa được chứng minh? Người xử lý cần đối chiếu dữ kiện nào trước khi chấp nhận cả hai chứng từ?

### Bài 5: Lỗi đầu năm

Company code C300 dùng năm tài chính trùng năm dương lịch. Document date là 30/12/2026, posting date là 04/01/2027. Document type ZG gán khóa 90. Chỉ có interval năm 2026; kỳ tháng 01/2027 đã mở.

Năm nào cần được kiểm tra cho interval? Việc sửa document date hoặc mở lại kỳ có giải quyết đúng dữ kiện thiếu không?

### Bài 6: Đánh số bên ngoài

ZE dùng khoảng ngoài 9400000001–9400000100 tại C400/2026. Số 9400000020 đã có. Kiểm tra ba yêu cầu: 9400000021, 9400000020 và 9500000021. Giả sử các điều kiện hạch toán khác đều hợp lệ.

Yêu cầu nào đạt điều kiện cấp số? Nêu nguyên nhân của hai trường hợp không đạt.

### Bài 7: Chứng từ nguồn

Một nhập kho có material document 5000000888 nhưng người dùng không tìm được chứng từ FI cùng số 5000000888. Họ cho rằng mất bút toán và muốn nhập kho lại.

Nêu ít nhất ba việc cần kiểm tra trước khi thực hiện thêm giao dịch.

### Bài 8: Chứng từ đảo

Một bút toán A có Nợ chi phí 8.000.000 VND, Có phải trả 8.000.000 VND. Ca đảo thông thường dùng chứng từ B mới với Nợ phải trả/Có chi phí cùng giá trị, cùng đối tượng. Không có negative posting hoặc chứng từ khác.

Tính tổng phát sinh Nợ, tổng phát sinh Có và tác động ròng. Có nên đưa số A trở lại khoảng để tái sử dụng không?

## 12. Đáp án tự đối chiếu

### Bài 1

Ba bộ khóa company code/document number/fiscal year khác nhau, nên chưa có bằng chứng trùng khóa FI. Không đổi số của chứng từ đã ghi chỉ vì phần document number giống nhau. Khi tổng hợp nhiều nguồn, cần giữ định danh hệ thống/client và dùng khóa ghép phù hợp.

### Bài 2

Thứ tự số là 9000000101 cho ZH, 9000000102 cho ZG và 9000000103 cho ZH. Báo cáo chỉ có ZG sẽ thấy 9000000102. Các số khác thuộc loại cùng dùng khoảng nên không phải gap của toàn khoảng theo dữ kiện.

### Bài 3

Dung lượng:

```text
9.300.010.000 − 9.300.000.001 + 1 = 10.000 số
```

Số còn lại:

```text
9.300.010.000 − 9.300.008.750 = 1.250 số
1.250 / 250 = 5 ngày
```

Đây là dự báo theo giả định ổn định, không phải cam kết thời gian vận hành. Cần xử lý trước khi đạt giới hạn, đồng thời tính các loại hoặc luồng khác nếu chúng cũng sử dụng khoảng.

### Bài 4

Cấp số nội bộ tạo các định danh FI khác nhau; nó chưa chứng minh hai hóa đơn nghiệp vụ là khác nhau. Phải đối chiếu ID nguồn, nội dung hóa đơn, supplier, company code, số tiền, thời điểm, trạng thái yêu cầu và chứng từ đã ghi. Nếu cùng nghiệp vụ bị ghi hai lần, xử lý theo quy trình sửa sai phù hợp và sửa cơ chế gửi lại/chống trùng; không chấp nhận chỉ vì hai số FI đều hợp lệ.

### Bài 5

Trong dữ kiện năm tài chính theo năm dương lịch, cần interval áp dụng cho 2027. Kỳ đã mở không tạo interval. Đổi document date không đổi posting date/fiscal year của ca. Cần bổ sung đúng interval hoặc làm rõ quyết định kỳ ghi nhận nếu dữ kiện kế toán ban đầu bị nhập sai.

### Bài 6

9400000021 nằm trong khoảng và chưa dùng, nên đạt điều kiện cấp số. 9400000020 đã tồn tại trong cùng C400/2026 nên trùng khóa. 9500000021 nằm ngoài khoảng. Với ca số trùng, tra cứu chứng từ đã có trước khi quyết định có phải lần gửi lại hay xung đột từ một giao dịch khác.

### Bài 7

Kiểm tra loại movement có tác động giá trị/kế toán trong trường hợp này hay không; mở liên kết từ material document/lịch sử để tìm FI; đọc đúng company code, fiscal year và số FI thực tế; kiểm tra trạng thái/log nếu bước kế toán lỗi. Không suy hai số phải bằng nhau và không nhập kho lại trước khi biết giao dịch cũ đã ghi những gì.

### Bài 8

Tổng phát sinh Nợ là 16.000.000 VND và tổng phát sinh Có là 16.000.000 VND. Tác động ròng trên hai tài khoản và đối tượng theo giả định bằng không. A và B vẫn là hai chứng từ cần truy vết; không tái sử dụng số A.

## 13. Phiếu xác nhận thiết kế

Trước khi xác nhận cấu hình đánh số đáp ứng yêu cầu, hãy trả lời rõ:

- Document type được chọn hoặc xác định từ nguồn nào?
- Loại tài khoản được phép và loại đảo có phù hợp nghiệp vụ không?
- Khóa number range liên kết đến interval nào ở từng company code/năm?
- Chế độ nội bộ/bên ngoài và quy tắc qua năm có đúng thiết kế không?
- Các khoảng có tránh chồng lấn và đủ dung lượng cho mọi loại dùng chung không?
- Hệ thống đích có đủ interval, trong khi trạng thái cấp số vận hành được bảo toàn không?
- Báo cáo và giao diện có dùng đủ khóa FI, giữ liên kết nguồn và kiểm soát gửi lại không?
- Các ca thành công, ca bị chặn và ca đảo đã có bằng chứng chứng từ lẫn bút toán chưa?
- Số trống đã được điều tra đúng phạm vi thay vì lấp bằng nghiệp vụ giả chưa?
- Yêu cầu số chính thức của địa phương, nếu có, đã được xác định theo cơ chế riêng chưa?

Một thiết kế đánh số tốt cho phép nhận diện đúng chứng từ, truy vết đến nguồn và xử lý lỗi mà không làm sai kỳ hoặc sinh bút toán trùng. Kết quả cần được xác nhận bằng chứng từ đã ghi cùng tác động kế toán, bên cạnh giá trị cấu hình.
