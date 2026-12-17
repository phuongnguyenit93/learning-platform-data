# Chạy truy vấn trên bộ chứng từ chuẩn để xác nhận kết quả

> Truy vấn chạy được chưa chứng minh báo cáo đúng. Muốn xác nhận một truy vấn phân tích SAP, phải biết chính xác chứng từ nào được tính, số nào đáng lẽ xuất hiện và người dùng nào được phép thấy chúng.
>
> Bài học xây dựng một bộ chứng từ tham chiếu có thể tính độc lập, chạy truy vấn trong phạm vi đã chốt, rồi đối chiếu khóa nguồn, số tiền, tổng nhóm, công thức và phân quyền. Kết quả cần bàn giao là bằng chứng có thể chạy lại, không chỉ ảnh chụp một tổng số khớp.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chốt hợp đồng chạy truy vấn gồm nguồn, phiên bản, grain, phạm vi thời gian, ledger, đơn vị tiền và quyền của người chạy.
2. Tạo bộ chứng từ chuẩn có kết quả kỳ vọng độc lập, gồm cả chứng từ đảo, điều chỉnh và bản ghi phải bị loại.
3. Thực hiện một lượt chạy có kiểm soát, phân biệt số dòng trình bày với tập khóa nguồn thực sự đóng góp vào kết quả.
4. Phát hiện trường hợp tổng chung đúng nhưng chi tiết sai, phép nối nhân dòng hoặc tỷ lệ tính sai sau tổng hợp.
5. Đưa ra kết luận chấp nhận hoặc không chấp nhận kèm bằng chứng, điều kiện chạy lại và người chịu trách nhiệm xử lý.

## 1. Bối cảnh và phạm vi xác nhận

Trọng tâm là truy vấn phân tích trên dữ liệu chứng từ SAP. Quy trình áp dụng khi kết quả được tiêu thụ trong công cụ phân tích của S/4HANA hoặc đi tiếp sang SAP Datasphere, BW/4HANA hay SAP Analytics Cloud, nhưng mỗi điểm tiêu thụ phải được kiểm tra trong đúng ngữ cảnh của nó. Một kết quả đúng tại truy vấn nguồn không tự động chứng nhận mọi mô hình và báo cáo phía sau.

Các mã truy vấn, người dùng, công ty và số chứng từ trong bài là **dữ liệu học tập tự dựng**, không phải dữ liệu của một doanh nghiệp hay tên đối tượng chuẩn có sẵn của SAP. Không cần tạo chứng từ trong production để làm bài. Khi thực hành thật, dùng hệ thống kiểm thử và dữ liệu đã được cho phép.

## 2. Hiểu đúng về bộ chứng từ chuẩn

### 2.1. Chuẩn vì có thể chứng minh, không phải vì đã xuất ra Excel

Bộ chứng từ chuẩn là một tập dữ liệu tham chiếu được người có trách nhiệm nghiệp vụ và dữ liệu thống nhất, có phạm vi, phiên bản và kết quả kỳ vọng rõ ràng. “Chuẩn” ở đây không có nghĩa SAP cung cấp một bộ chứng từ dùng được cho mọi khách hàng.

Một bộ tham chiếu cần có ba phần:

| Thành phần | Nội dung tối thiểu | Tác dụng |
|---|---|---|
| Danh sách đóng góp | Khóa nguồn đủ định danh, thuộc tính lọc, số tiền gốc, đơn vị, quan hệ đảo/điều chỉnh | Biết đúng những gì phải được tính |
| Danh sách loại trừ | Chứng từ gần giống nhưng khác ledger, ngày hạch toán, trạng thái hoặc loại số đo | Chứng minh bộ lọc không lấy thừa |
| Kỳ vọng và xuất xứ | Cách lấy từ nguồn đã được duyệt, quy tắc dấu, công thức, kết quả theo nhóm, người duyệt và phiên bản | Có cơ sở độc lập để xác nhận truy vấn |

Không lấy chính truy vấn đang kiểm thử để tạo toàn bộ bảng kỳ vọng rồi coi việc hai bảng giống nhau là bằng chứng. Hai đầu có thể dùng chung một phép nối sai. Nên đối chiếu từ chứng từ nguồn hoặc báo cáo chuẩn có phạm vi được xác minh, sau đó tính lại bằng phương pháp độc lập. Báo cáo chuẩn cũng phải được kiểm tra ledger, kỳ, tiền tệ và quyền, không được mặc nhiên coi là đúng phạm vi.

### 2.2. Tách kiểm tra kỹ thuật khỏi xác nhận số liệu

Tài liệu SAP về Custom Analytical Queries and Services phân biệt thao tác kiểm tra, xem trước và công bố truy vấn. Kiểm tra kỹ thuật giúp phát hiện lỗi đối tượng; xem trước giúp quan sát kết quả trong ngữ cảnh thử. Chúng không thay thế đối chiếu nghiệp vụ với chứng từ nguồn. [SAP: Creating Custom Queries](https://help.sap.com/docs/ABAP_PLATFORM_NEW/b5670aaaa2364a29935f40b16499972d/3f5b57166e584b108e1b3cba5bd08f0a.html?locale=en-US)

Tương tự, bảng xem trước dữ liệu của một view nền không nhất thiết biểu diễn đầy đủ ngữ nghĩa của truy vấn phân tích bên trên. Tài liệu danh mục General Ledger nêu sự khác nhau giữa các nội dung về số phát sinh, số dư và các nội dung cần thực thi qua analytical query phù hợp. Vì vậy, phải chọn đúng đối tượng và đúng đường chạy, không chỉ chọn một view có những cột trông tương tự. [SAP: CDS Views for General Ledger Accounting](https://help.sap.com/docs/r/0f69f8fb28ac4bf48d2b57b9637e81fa/LATEST/en-US/535accb2502d43369578f56a3a887a78.html)

| Bằng chứng | Chứng minh được | Chưa chứng minh được |
|---|---|---|
| Check thành công | Đối tượng vượt qua kiểm tra kỹ thuật tương ứng | Tập chứng từ và số tiền đúng |
| Preview hiện một bảng | Runtime tạo được một kết quả với ngữ cảnh hiện tại | Đúng phiên bản công bố, đúng phạm vi nghiệm thu |
| Grand total khớp | Một tổng số bằng kỳ vọng | Không mất cặp bù trừ, không phân loại sai |
| Khóa, tổng nhóm, công thức và quyền cùng đạt | Các tiêu chí đã định được kiểm chứng | Những phạm vi chưa nằm trong bộ kiểm thử |

Tên ứng dụng và thao tác có thể khác giữa các edition và release. Khi làm thật, ghi đúng sản phẩm, release và tài liệu tương ứng; không áp dụng máy móc một đường dẫn giao diện cho mọi hệ thống.

## 3. Chốt hợp đồng chạy trước khi bấm Run

Một lượt chạy chỉ so sánh được với kỳ vọng khi hai phía có cùng hợp đồng dữ liệu. Mẫu dưới đây được điền đầy đủ cho tình huống trong bài.

| Mục | Giá trị của bộ tham chiếu R0 |
|---|---|
| Mục đích | Xác nhận số phát sinh doanh thu thuần và tỷ lệ hoàn thành kế hoạch tháng |
| Truy vấn | `ZQ_REV_CHECK_V1`, mã minh họa; ghi thêm provider, phiên bản công bố và mốc triển khai khi chạy thật |
| Nguồn | Hệ thống giả lập `EDU-S4`, client `100`; không gộp nhiều hệ thống có khóa trùng nhau |
| Ledger | `0L`; không lấy ledger khác vào cùng tổng |
| Công ty | `A100`, `B200` |
| Thời gian | Posting Date từ 01/11/2026 đến hết 30/11/2026; năm tài chính 2026, kỳ 011 theo biến thể năm tài chính lịch được giả định riêng cho bộ này |
| Phiên bản dữ liệu | Snapshot R0, chỉ chứa dữ liệu đã hạch toán và được thu nhận đầy đủ trước mốc chốt 01/12/2026 08:00, múi giờ UTC+07:00 |
| Đối tượng được tính | Dòng tài khoản thuộc tập `REV` đã được người phụ trách tài khoản xác nhận; bao gồm dòng đảo và điều chỉnh hợp lệ |
| Số đo | Doanh thu thuần từ số phát sinh, không phải số dư cuối kỳ |
| Dấu | Chuẩn hóa số FI: Nợ dương, Có âm; doanh thu đóng góp = âm của số FI đã chuẩn hóa |
| Tiền tệ | Số tiền theo đồng tiền công ty, VND cho cả hai công ty trong bộ này |
| Độ chi tiết nguồn | Một dòng đóng góp theo hệ thống, client, ledger, công ty, năm tài chính, số chứng từ kế toán, số dòng ledger |
| Độ chi tiết kết quả chính | Công ty × tháng; không đòi hỏi mỗi dòng nguồn hiện thành một dòng kết quả |
| Kế hoạch | Công ty × tháng, VND; A100: 100 triệu, B200: 70 triệu |
| Người chạy | `U-AB`, được phép xem cả hai công ty trong yêu cầu kiểm thử |
| Sai số | Số VND nguyên khớp tuyệt đối trong bộ này; tỷ lệ so sánh bằng giá trị chưa làm tròn, trình bày hai chữ số thập phân |

**Mốc chốt không tự trở thành tham số time-travel.** Nếu truy vấn chỉ đọc dữ liệu hiện hành, việc nhập ngày hạch toán không khôi phục dữ liệu như tại 08:00. Cần có snapshot/provider kiểm thử đã đóng băng, hoặc một cơ chế tái lập dữ liệu được hệ thống hỗ trợ và quản trị chấp thuận. Ghi cả mốc dữ liệu nguồn và trạng thái thu nhận; một watermark hiển thị mới nhưng còn lỗi tải không đủ chứng minh snapshot đầy đủ.

Kiểm tra cả giá trị tham số nhập vào lẫn giá trị thực sự có hiệu lực: bộ lọc mặc định, biến bắt buộc, khoảng loại trừ, lựa chọn lưu trong biến thể, bộ lọc cấp ứng dụng và hạn chế do quyền. Chuỗi “2026-11” trên tiêu đề không đủ xác nhận Posting Date đã đúng.

Nếu fiscal variant khác năm lịch, kỳ 011 có thể không tương ứng tháng 11. Không đồng nhất Fiscal Period với tháng dương lịch chỉ vì trong bộ tự dựng này chúng trùng nhau.

SAP View Browser có thể mở nội dung của analytical query phù hợp và yêu cầu nhập các tham số liên quan. Đây là một đường kiểm tra hữu ích khi được release hỗ trợ, nhưng phải lưu lại đúng đối tượng, trạng thái và ngữ cảnh sử dụng. [SAP: View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html)

## 4. Xây bộ tham chiếu nhỏ nhưng bắt được lỗi lớn

### 4.1. Khóa và quy tắc tiền tệ

Trong tình huống này, khóa nguồn đầy đủ là:

```text
SourceSystem + Client + Ledger + CompanyCode
+ FiscalYear + AccountingDocument + LedgerLineItem
```

Đây là khóa của bộ dữ liệu minh họa, cần kiểm tra lại trường khóa được công bố của provider thật. Nếu provider còn phân biệt thêm loại dòng hoặc nguồn dữ liệu, phải đưa chúng vào định danh. Không dùng riêng số chứng từ hoặc riêng số dòng làm khóa; cũng không coi số chứng từ thanh toán, billing và accounting là cùng một loại khóa.

Bảng dùng `K1` đến `K9` làm bí danh của các khóa đầy đủ. Cột số tiền trình bày theo **triệu VND**, còn dữ liệu kiểm tra chi tiết giữ VND nguyên. Ví dụ 100 trong bảng tương ứng 100.000.000 VND, không phải 100 VND.

### 4.2. Chín dòng được tính trong R0

Mọi dòng dưới đây có SourceSystem `EDU-S4`, client `100`, ledger `0L`, FiscalYear `2026`, Posting Date thuộc tháng 11 và trạng thái đã hạch toán trước mốc chốt R0.

| Bí danh | Công ty | Chứng từ / dòng ledger | Ngày hạch toán | Ý nghĩa nghiệp vụ | FI chuẩn hóa, triệu VND | Doanh thu, triệu VND |
|---|---|---|---|---|---:|---:|
| K1 | A100 | 900001 / 001 | 03/11 | Ghi nhận ban đầu | -100 | 100 |
| K2 | A100 | 900002 / 001 | 04/11 | Đảo K1, có liên kết nguồn xác nhận | 100 | -100 |
| K3 | A100 | 900003 / 001 | 04/11 | Ghi nhận thay thế | -90 | 90 |
| K4 | A100 | 900004 / 001 | 12/11 | Điều chỉnh giảm đã hạch toán | 15 | -15 |
| K5 | A100 | 900005 / 001 | 18/11 | Điều chỉnh tăng đã hạch toán | -10 | 10 |
| K6 | B200 | 900001 / 001 | 05/11 | Ghi nhận ban đầu | -80 | 80 |
| K7 | B200 | 900002 / 001 | 07/11 | Ghi nhận ban đầu | -30 | 30 |
| K8 | B200 | 900003 / 001 | 08/11 | Đảo K7, có liên kết nguồn xác nhận | 30 | -30 |
| K9 | B200 | 900004 / 001 | 08/11 | Ghi nhận thay thế | -25 | 25 |

K1 và K6 có cùng số chứng từ và số dòng nhưng khác công ty, do đó là hai dòng hợp lệ. Không loại K6 bằng thao tác distinct trên số chứng từ.

Mỗi dòng trong bảng là **phần đóng góp thuộc REV**, không phải toàn bộ journal entry. Trong dữ liệu tự dựng, mỗi chứng từ có dòng đối ứng ngoài REV làm chứng từ cân bằng. Cộng toàn bộ Nợ/Có của một chứng từ để được 0 không phải cách tính doanh thu. Khi lấy dữ liệu thật, giữ đường truy vết đến chứng từ đầy đủ nhưng chỉ cộng đúng phần được định nghĩa cho số đo.

Các nhãn “ghi nhận”, “đảo”, “điều chỉnh” ở đây là phân loại nghiệp vụ đã được xác nhận từ dữ liệu nguồn. Không suy ra quan hệ đảo chỉ từ hai số tiền trái dấu; không áp một danh sách document type tự đoán cho mọi doanh nghiệp.

### 4.3. Kỳ vọng tính độc lập

```text
A100 = 100 - 100 + 90 - 15 + 10 = 85 triệu VND
B200 = 80 + 30 - 30 + 25       = 105 triệu VND
Tổng = 85 + 105                = 190 triệu VND
Tổng số FI chuẩn hóa           = -190 triệu VND
```

Đối chiếu thêm theo phân loại đã duyệt:

| Nhóm nghiệp vụ | Số dòng đóng góp | Doanh thu, triệu VND |
|---|---:|---:|
| Ghi nhận ban đầu và thay thế | 5 | 325 |
| Đảo | 2 | -130 |
| Điều chỉnh giảm | 1 | -15 |
| Điều chỉnh tăng | 1 | 10 |
| Tổng | 9 | 190 |

Kiểm tra theo công ty bắt được phân bổ sai; kiểm tra theo nhóm nghiệp vụ bắt được mất cặp bù trừ. Cả hai bổ sung cho kiểm tra grand total, không thay thế lẫn nhau.

### 4.4. Những dòng phải bị loại

Chuẩn bị các dòng âm tính ở cùng môi trường kiểm thử, có khóa đầy đủ riêng. Chúng không thuộc chín dòng R0 và không cộng vào 190 triệu.

| Dòng kiểm soát | Khác biệt chủ ý | Kỳ vọng trong R0 |
|---|---|---|
| X1: doanh thu 12 triệu | Posting Date 01/12/2026 dù ngày chứng từ là 30/11 | Bị loại theo Posting Date |
| X2: doanh thu 7 triệu | Ledger khác `0L` | Bị loại theo ledger |
| X3: doanh thu 20 triệu | Chưa hạch toán, ở phạm vi parked tương ứng của nguồn | Không đi vào số phát sinh đã hạch toán |
| X4: dòng đối ứng của K3 | Không thuộc tập tài khoản REV | Không được cộng vào doanh thu |
| X5: chứng từ tháng 11, doanh thu -5 triệu | Được hạch toán/thu nhận sau mốc chốt R0 | Không thuộc snapshot R0; xử lý trong phiên bản dữ liệu mới |

Một provider chỉ chứa chứng từ đã hạch toán có thể không đưa X3 ra ngay từ đầu. Khi đó bằng chứng nằm ở phạm vi provider và bộ đối chiếu nguồn, không phải một điều kiện lọc giả tạo trên trường không tồn tại. Cần phân biệt “nguồn không chứa loại bản ghi này” với “truy vấn đã lọc loại bản ghi này”.

## 5. Quy trình thực thi và thu bằng chứng

```mermaid
flowchart TD
    A["Chốt mục đích và người duyệt"] --> B["Định nghĩa grain và số đo"]
    B --> C["Đóng băng bộ tham chiếu R0"]
    C --> D["Tính kỳ vọng độc lập"]
    D --> E["Chọn đúng query và phiên bản"]
    E --> F["Kiểm tra tham số và quyền"]
    F --> G["Chạy đúng runtime mục tiêu"]
    G --> H["So tập khóa và tổng nhóm"]
    H --> I["So tiền tệ và công thức"]
    I --> J["Chạy ca loại trừ và phân quyền"]
    J --> K{"Mọi tiêu chí bắt buộc đạt?"}
    K -->|Có| L["Lưu biên bản chấp nhận có phạm vi"]
    K -->|Không| M["Khoanh vùng và giữ bằng chứng lỗi"]
    M --> N["Sửa trong phạm vi được phép"]
    N --> G
```

### Bước 1: Khóa đầu vào và kỳ vọng

Người phụ trách nghiệp vụ xác nhận tập REV, quy tắc đảo và dấu; người phụ trách nguồn xác nhận khóa, trạng thái hạch toán, snapshot và thời điểm thu nhận. Lưu danh sách K1–K9, X1–X5 cùng bảng kỳ vọng trong kho bằng chứng được phép truy cập. Việc duyệt bộ này không đồng nghĩa duyệt triển khai truy vấn.

Không thay đổi bộ kỳ vọng chỉ để cho bằng kết quả vừa chạy. Nếu nghiệp vụ thay đổi định nghĩa, tạo phiên bản tham chiếu mới, ghi lý do và tính lại độc lập trước lượt nghiệm thu mới.

### Bước 2: Nhận diện đúng đối tượng và phiên bản

Ghi tên kỹ thuật, provider, hệ thống, client, edition/release, mốc triển khai và trạng thái được sử dụng. Nếu chỉnh sửa chưa công bố, bản xem trước của người phát triển có thể khác bản người dùng đang chạy. Chạy kiểm thử ở đúng phiên bản định bàn giao; thử bản nháp riêng thì phải gắn nhãn riêng.

Không tự công bố truy vấn chỉ để có một ảnh kết quả. Thực hiện publish hoặc triển khai theo quyền và quy trình thay đổi đã được duyệt; xác nhận số liệu là một đầu vào cho quyết định đó.

### Bước 3: Ghi ngữ cảnh có hiệu lực

Nhập Posting Date, ledger, công ty, kỳ và tiền tệ theo hợp đồng. Ghi các biến, bộ lọc mặc định, ngày quy đổi nếu có, ngôn ngữ cho phần mô tả và người dùng chạy. Chụp hoặc xuất phần lựa chọn có hiệu lực, không chỉ trang nhập lựa chọn.

Nếu giao diện không bộc lộ đủ ngữ cảnh, bổ sung log hoặc thông tin vận hành được phép để xác nhận. Không đoán rằng hai lượt chạy giống nhau vì dùng cùng một bookmark.

### Bước 4: Chạy và thu kết quả trước khi giải thích

Lưu mã lượt chạy, thời điểm có múi giờ, thời lượng quan sát được, phiên bản dữ liệu, thông báo runtime và kết quả nguyên bản được phép lưu. Nếu gặp timeout, báo lỗi hoặc dữ liệu chưa tải xong, lượt đó chưa có kết quả hợp lệ để nghiệm thu. Không coi màn hình trống là số 0.

Phân biệt kết quả từ cache với dữ liệu sau lần tải mới bằng cơ chế được sản phẩm hỗ trợ. Không xóa cache hoặc đổi thiết lập toàn hệ thống một cách tùy tiện. Nếu không xác minh được dữ liệu thuộc R0, đánh dấu lượt chạy chưa đủ điều kiện so sánh.

### Bước 5: So tập đóng góp, không chỉ đếm hàng trên màn hình

Ở grain công ty × tháng, truy vấn có thể trả về hai dòng A100 và B200. Con số đó không mâu thuẫn với chín dòng nguồn. Phải so tập khóa đóng góp bằng đường drilldown, truy vết hoặc báo cáo chi tiết được provider và quyền hỗ trợ.

Nếu truy vấn không cung cấp khóa nguồn, dùng một đường trích xuất chi tiết độc lập đã được phê duyệt và cùng phạm vi dữ liệu. Không tự thêm khóa chứng từ vào truy vấn chính nếu việc đó đổi grain hoặc ngữ nghĩa số đo. Nếu không có cách chứng minh tập đóng góp, ghi rõ giới hạn kiểm thử và chưa ký tiêu chí tính đầy đủ của chứng từ.

```text
Thiếu = tập khóa kỳ vọng - tập khóa thực tế đóng góp
Thừa  = tập khóa thực tế đóng góp - tập khóa kỳ vọng
Lặp   = khóa xuất hiện nhiều hơn số lần hợp lệ theo grain đã chốt
```

Với R0, kỳ vọng thiếu = 0, thừa = 0, lặp = 0 và đúng chín khóa phân biệt. “Lặp” phải đánh giá trước một phép tổng hợp có thể che mất sự nhân dòng, bằng bằng chứng ở tầng chi tiết phù hợp. Chỉ đếm khóa distinct sau khi join chưa đủ phát hiện số tiền đã bị nhân đôi.

### Bước 6: So số đo, tổng nhóm và công thức

So từng đóng góp nếu được phép, rồi so công ty, nhóm nghiệp vụ và tổng chung. Với bảng này, số VND nguyên phải khớp; không dùng sai số phần trăm để bỏ qua một chứng từ thiếu. Tỷ lệ trình bày có thể được làm tròn, nhưng đối chiếu bằng giá trị trước làm tròn hoặc một sai số đã định riêng cho tỷ lệ.

Nếu một ca có quy đổi ngoại tệ, ghi đồng tiền nguồn/đích, loại tỷ giá, ngày tỷ giá, phạm vi quy đổi, thời điểm làm tròn và sai số tuyệt đối đã duyệt. Không dùng cùng một ngưỡng chung cho số tiền, tỷ lệ và số lượng khóa.

### Bước 7: Chạy lại dưới các quyền được yêu cầu

Chạy các ca công ty A, công ty B, cả hai và không được phép truy cập. Kiểm tra đường hiển thị, drilldown và xuất dữ liệu nào nằm trong yêu cầu bàn giao. Một tài khoản phát triển xem đúng chưa chứng minh tài khoản nghiệp vụ được phân quyền đúng.

SAP phân biệt quyền truy cập chức năng với các hạn chế dữ liệu; đọc CDS có thể chịu kiểm soát theo giá trị trường. Khi chứng minh quyền, kiểm tra đúng người dùng và đường truy cập thay vì chỉ so danh sách ứng dụng có thể mở. [SAP: Authorization Basics](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6aa39f1ac05441e5a23f484f31e477e7/3461653ff5cc4cb1b13e578cadc412bb.html)

## 6. Những phản ví dụ bắt buộc phải thử

### 6.1. Tổng vẫn đúng khi mất hai chứng từ

Nếu truy vấn bỏ cả K1 và K2, kết quả vẫn là 190 triệu vì `100 - 100 = 0`. Tuy nhiên chỉ còn bảy khóa; nhóm ghi nhận còn 225 triệu và nhóm đảo còn -30 triệu. Đây là **FAIL**, không phải chênh lệch có thể bỏ qua.

Ngược lại, bỏ riêng K2 làm A100 thành 185 triệu, B200 vẫn 105 triệu, tổng thành 290 triệu. Việc mất dòng đảo cho thấy quy tắc “chỉ lấy số tiền dương” hoặc “bỏ mọi dòng đảo” không phù hợp với số phát sinh thuần của bài này.

### 6.2. Tổng chung đúng nhưng công ty sai

Một phép ánh xạ chiều sai gắn doanh thu K9 vào A100 thay vì B200 sẽ cho A100 = 110 triệu, B200 = 80 triệu, tổng vẫn 190 triệu. Khóa nguồn K9 vẫn thuộc B200; lỗi nằm ở thuộc tính công ty được hiển thị hoặc dùng nhóm.

Phải so thuộc tính chiều với nguồn, không chỉ kiểm tra số tiền. Không sửa khóa nguồn để làm cho báo cáo nhìn có vẻ tự nhất quán.

### 6.3. Nối mô tả làm nhân tiền

Giả sử mỗi tài khoản có hai dòng mô tả theo ngôn ngữ và phép nối không ràng buộc ngôn ngữ hoặc tính duy nhất đúng yêu cầu. Mỗi dòng đóng góp bị nhân đôi: có 18 dòng trung gian, vẫn chỉ chín khóa distinct nhưng doanh thu thành 380 triệu.

Nếu chỉ K3 bị nhân đôi, tổng là 280 triệu. Không chữa bằng `SUM(DISTINCT amount)`: hai chứng từ hợp lệ có thể có cùng số tiền. Cần xác định quan hệ nối, khóa, điều kiện hiệu lực/ngôn ngữ và tính duy nhất ở đúng grain.

### 6.4. Kế hoạch bị lặp và tỷ lệ tổng tính sai

Kế hoạch có grain công ty × tháng, không phải dòng chứng từ:

| Công ty | Thực tế, triệu VND | Kế hoạch, triệu VND | Hoàn thành |
|---|---:|---:|---:|
| A100 | 85 | 100 | 85,00% |
| B200 | 105 | 70 | 150,00% |
| Tổng | 190 | 170 | 111,76% |

```text
Tỷ lệ tổng đúng = SUM(thực tế) / SUM(kế hoạch)
                 = 190 / 170 = 1,1176470588…
Biểu diễn theo phần trăm: 111,76470588…%
Trung bình hai tỷ lệ công ty = (85% + 150%) / 2 = 117,50%  → sai
```

Nếu nối kế hoạch 100 của A100 vào năm dòng nguồn và 70 của B200 vào bốn dòng rồi cộng, mẫu số trở thành `5 × 100 + 4 × 70 = 780`, tỷ lệ chỉ còn 24,36%. Đưa hai vế về grain tương thích trước khi tính, hoặc dùng ngữ nghĩa tổng hợp phù hợp đã được thiết kế và kiểm chứng. Không sửa riêng dòng tổng trên giao diện để che lỗi mô hình.

SAP mô tả sự khác nhau giữa tổng hợp số đo ở cube và tính công thức ở query; đây là lý do cần thử công thức tại nhiều mức drilldown, không chỉ nhìn từng ô. Cách khai báo cụ thể phụ thuộc loại CDS query và release. [SAP: Using ABAP CDS Analytical Queries](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361385699.html)

Nếu kế hoạch bằng 0, hợp đồng phải quy định tỷ lệ không xác định, thông báo hoặc quy tắc khác đã duyệt. Không âm thầm thay mẫu số bằng 1 để tránh lỗi chia.

### 6.5. Bản ghi đến muộn và bản ghi gửi lại

X5 là một điều chỉnh giảm 5 triệu của A100, Posting Date trong tháng 11 nhưng được hạch toán/thu nhận sau mốc R0. Khi tạo snapshot R1 có X5, kỳ vọng mới là A100 = 80 triệu, B200 = 105 triệu, tổng = 185 triệu và mười khóa. R0 không sai chỉ vì R1 khác; chúng là hai phiên bản dữ liệu khác nhau.

Nếu pipeline giao lại K3 mà nguồn không phát sinh dòng mới, không được cộng thêm 90 triệu lần nữa. Nếu nguồn có một chứng từ hợp lệ khác, khóa đầy đủ khác, số tiền cũng là 90 triệu thì đó có thể là đóng góp mới. Kiểm tra định danh và trạng thái nguồn, không khử lặp chỉ theo số tiền/ngày/nội dung mô tả.

### 6.6. Ngoại tệ là một ca khác, không cộng lẫn vào R0

Một nhánh kiểm thử độc lập có thêm 50 USD và hợp đồng quy đổi cố định 25.000 VND/USD. Phần đóng góp quy đổi là 1.250.000 VND, tức 1,25 triệu; nếu toàn bộ phạm vi của nhánh đó là R0 cộng dòng này, tổng kỳ vọng là 191,25 triệu VND.

Không cộng 50 vào 190 triệu hoặc báo 240 triệu. Cũng không giả định một trường `Amount` luôn có cùng vai trò tiền tệ với trường tên tương tự ở provider khác. Ca này chỉ hợp lệ khi trường tiền, mã tiền và quy tắc quy đổi của đối tượng thật được xác nhận.

## 7. Kiểm tra phân quyền bằng cùng bộ chứng từ

Các tài khoản dưới đây là vai trò kiểm thử giả định, không phải tên business role chuẩn của SAP.

| Người dùng kiểm thử | Yêu cầu được phép | Kỳ vọng số liệu | Kiểm tra thêm |
|---|---|---|---|
| U-A | Chỉ A100 | 85 triệu; 5 khóa đóng góp | Không thấy B200 qua đường đọc/xuất nằm trong phạm vi kiểm thử |
| U-B | Chỉ B200 | 105 triệu; 4 khóa đóng góp | Không thấy A100 |
| U-AB | A100 và B200 | 190 triệu; 9 khóa đóng góp | Tổng và chi tiết đều đúng |
| U-TOTAL | Chỉ xem tổng hai công ty theo thiết kế đã duyệt | Tổng 190 triệu | Không được suy diễn rằng được phép xem chứng từ chi tiết |
| U-0 | Không được truy cập dữ liệu bảo vệ | Không trả dữ liệu bảo vệ, kể cả tổng | Phân biệt bị từ chối với một kết quả nghiệp vụ bằng 0 |

Nếu hệ thống chưa có cơ chế đáp ứng vai trò tổng hợp U-TOTAL, đánh dấu yêu cầu chưa được đáp ứng; không dùng quyền chi tiết rộng hơn để giả lập rồi coi là đạt. Việc xem tổng cũng là quyền truy cập dữ liệu, không phải mặc nhiên vô hại.

U-A không thấy B200 là kết quả đúng theo quyền, không phải lỗi thiếu 105 triệu. Khi đối chiếu, tập kỳ vọng phải là phần giao giữa phạm vi nghiệp vụ với phạm vi được phép. Tuy nhiên, một bộ lọc giao diện chỉ ẩn B200 không đủ chứng minh hạn chế an toàn nếu đường xuất dữ liệu vẫn trả B200.

Trong S/4HANA Cloud Public Edition, cấu hình business role có các nội dung về catalog và hạn chế; người kiểm thử cần đối chiếu thiết kế quyền thực tế thay vì suy từ tên role. Không thay đổi quyền production để thuận tiện cho một lượt chạy. [SAP: Maintain Business Roles](https://help.sap.com/docs/sap_s4hana_cloud/53e36b5493804bcdb3f6f14de8b487dd/8980ad05330b4585ab96a8e09cef4688.html)

Bằng chứng phân quyền phải lưu theo quyền truy cập phù hợp. Tránh đưa chi tiết công ty B200 vào gói bằng chứng gửi cho người chỉ được xem A100; có thể tách gói nghiệp vụ hạn chế và gói kiểm toán có quyền đầy đủ.

## 8. Sản phẩm mẫu: hồ sơ nghiệm thu đầu-cuối

### 8.1. Tình huống

Đội báo cáo cần đưa số doanh thu thuần tháng 11 vào báo cáo quản trị. Bản thử hiển thị 190 triệu và nhóm phát triển cho rằng đã hoàn thành. Người nghiệm thu yêu cầu chứng minh thêm tính đầy đủ của chứng từ, công thức kế hoạch và quyền theo công ty.

Áp dụng R0 ở trên, đầu ra cần có: hợp đồng chạy đã duyệt, danh sách đóng góp và loại trừ, kết quả tính độc lập, lựa chọn thực thi, kết quả runtime, đối chiếu khóa/tổng nhóm/công thức, ca phân quyền và quyết định nghiệm thu. Các ảnh chụp bổ sung cho những tài liệu này, không thay thế chúng.

### 8.2. Các quyết định thiết kế và lý do

1. **Giữ cả cặp đảo trong bộ chuẩn.** Tổng bù trừ bằng 0 là phép thử chủ ý để bắt lỗi mà kiểm tra tổng chung không thấy. Chỉ lấy các chứng từ còn hiệu lực theo một cách hiểu khác sẽ làm mất mục tiêu kiểm tra số phát sinh đã định.
2. **Giữ kế hoạch ở grain công ty × tháng.** Dùng dữ liệu kế hoạch ở mức này giúp phân biệt lỗi nối nhân kế hoạch với lỗi cộng doanh thu, đồng thời chứng minh tỷ lệ tổng được tính lại từ tử và mẫu tổng.
3. **Chốt snapshot và người dùng cho mỗi run.** Cùng query nhưng khác độ mới dữ liệu hoặc quyền sẽ có tập đầu vào khác. Không quy mọi chênh lệch về lỗi câu truy vấn trước khi xác định điều này.
4. **Chấp nhận theo nhiều bất biến.** Không thiếu/thừa/lặp khóa, đúng công ty, đúng nhóm nghiệp vụ, đúng tiền và không lộ dữ liệu là các điều kiện độc lập. Điều kiện này không bù cho điều kiện khác.

### 8.3. Bảng đối chiếu minh họa đã điền

Đây là **quan sát giả lập phục vụ lời giải**, không phải kết quả từ một tenant SAP đã được truy cập trong bài. Khi chạy thật, phải thay cột quan sát bằng bằng chứng của run thực tế.

| Tiêu chí | Kỳ vọng R0 | Quan sát giả lập của bản sửa | Kết luận trong tình huống |
|---|---|---|---|
| Phiên bản, tham số, snapshot, U-AB | Đúng hợp đồng R0 | Khớp hồ sơ run | Đạt |
| Tập đóng góp | 9 khóa; thiếu/thừa/lặp đều 0 | 9; 0/0/0 | Đạt |
| A100 / B200 | 85 / 105 triệu VND | 85 / 105 | Đạt |
| Nhóm ghi nhận / đảo | 325 / -130 triệu VND | 325 / -130 | Đạt |
| Điều chỉnh giảm / tăng | -15 / 10 triệu VND | -15 / 10 | Đạt |
| Tổng doanh thu / kế hoạch | 190 / 170 triệu VND | 190 / 170 | Đạt |
| Tỷ lệ tổng | 111,76470588…% | Hiện 111,76%; giá trị gốc khớp | Đạt |
| X1–X5 trong R0 | Không thuộc tập đóng góp | Không xuất hiện trong bằng chứng chi tiết | Đạt |
| Quyền theo ma trận đã duyệt | Không vượt phạm vi từng tài khoản | Các đường thử phù hợp yêu cầu | Đạt |

Biên bản dưới đây là **sản phẩm đầu ra hoàn chỉnh của lượt mô phỏng SIM-R0-001**. Các mã EV là mã mục hồ sơ nội bộ của ví dụ, được ánh xạ ngay trong bảng; chúng không phải liên kết đến một kho bằng chứng thực tế. Chỉ cột quan sát giả lập ở trên được dùng cho quyết định mô phỏng này.

| Mã mục hồ sơ | Nội dung của sản phẩm mẫu |
|---|---|
| EV-01 | Hợp đồng R0 tại mục 3: nguồn, grain, dấu, tiền tệ, quyền và ngưỡng so sánh |
| EV-02 | Tập đóng góp K1–K9, ca loại trừ X1–X5 và phép tính độc lập tại mục 4 |
| EV-03 | Bảng đối chiếu đã điền tại mục 8.3, với thiếu/thừa/lặp đều bằng 0 |
| EV-04 | Ma trận quyền tại mục 7: U-A=85, U-B=105, U-AB=190 triệu; U-TOTAL chỉ tổng; U-0 không dữ liệu bảo vệ |
| EV-05 | Biên bản quyết định mô phỏng bên dưới; nhánh lỗi và quy tắc chạy lại tại mục 8.4 |

```text
Mã run: SIM-R0-001; loại: mô phỏng học tập, không phải run tenant
Bộ tham chiếu: R0, doanh thu thuần tháng 11/2026, VND
Phạm vi: EDU-S4 / client 100 / 0L / A100+B200 / U-AB
Đối tượng minh họa: ZQ_REV_CHECK_V1; đầu vào là bảng đóng băng EV-02
Runtime của mẫu: tính và đối chiếu trên bộ bảng trong bài
Nguồn dữ liệu: R0, chốt 01/12/2026 08:00 UTC+07:00 theo EV-01
Kỳ vọng và quan sát mô phỏng: A100=85; B200=105; tổng=190 triệu VND
Tập đóng góp: 9 khóa; thiếu=0; thừa=0; lặp=0
Nhóm ghi nhận=325; đảo=-130; giảm=-15; tăng=10 triệu VND
Kế hoạch: A100=100; B200=70; tổng=170 triệu VND
Hoàn thành: A100=85%; B200=150%; tổng=(190/170)×100%
Trình bày tỷ lệ tổng: 111,76%; so sánh bằng biểu thức gốc
Ca âm tính: X1–X5 không thuộc R0
Ca quyền: khớp ma trận EV-04, không lộ dữ liệu ngoài quyền
Mục hồ sơ dùng ra quyết định: EV-01, EV-02, EV-03, EV-04, EV-05
Quy tắc quyết định: chỉ chấp nhận nếu mọi tiêu chí bắt buộc đều đạt
Quyết định của bài giải: CHẤP NHẬN MÔ PHỎNG, chỉ trong phạm vi R0
Chủ thể chịu trách nhiệm trong ca: người nghiệm thu và chủ số đo REV
Điều kiện chạy lại: đổi dữ liệu, query/provider, bộ lọc, công thức hoặc quyền
Ngoài phạm vi: tiền tệ khác, ledger khác, R1 và báo cáo hạ nguồn
Tình trạng thực thi thật: chưa chạy tenant; không phê duyệt triển khai
```

Khi chuyển mẫu sang kiểm thử thật, phải thay mô phỏng bằng query/provider và phiên bản thực, runtime mục tiêu, mã run, thời điểm, danh tính người thực hiện/người duyệt và bằng chứng nguyên bản được phép chia sẻ. Không ký “đạt trên production” bằng bảng giả lập này; thiếu bằng chứng thực tế thì trạng thái nghiệm thu thật vẫn chưa đạt điều kiện kết luận.

### 8.4. Xử lý khi không đạt

Nếu tổng 190 nhưng chỉ có bảy khóa, ghi rõ lỗi mất K1/K2 và giữ bằng chứng trước sửa. Nếu tổng 190 nhưng A100/B200 là 110/80, khoanh vùng ánh xạ chiều. Nếu query nguồn đúng mà báo cáo SAC sai, mở một lần kiểm tra riêng tại tầng tiêu thụ với cùng phiên bản dữ liệu, bộ lọc và người dùng.

Sau sửa, chạy lại toàn bộ tiêu chí bị ảnh hưởng và các bất biến chống hồi quy, không chỉ ô từng sai. Khi thay provider hoặc quy tắc dấu/tiền tệ, phạm vi chạy lại thường rộng hơn một dòng giao diện. Định nghĩa thay đổi thì tạo phiên bản kỳ vọng mới; sửa lỗi thực thi không phải lý do tự thay số kỳ vọng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hậu quả | Cách sửa đúng trọng tâm |
|---|---|---|
| Chỉ so grand total | Bỏ lọt mất cặp bù trừ hoặc sai công ty | So tập đóng góp và ít nhất các phân nhóm có ý nghĩa |
| Dùng ngày chứng từ thay ngày hạch toán mà không ghi rõ | Lệch kỳ và sai đối chiếu | Chốt trường thời gian, khoảng bao gồm và biến thể kỳ |
| Cộng nhiều ledger cùng một số đo | Ghi nhận trùng hoặc khác định nghĩa | Chốt ledger và đối chiếu đúng phạm vi nguồn |
| Dùng dấu hiển thị làm dấu nguồn | Đảo doanh thu hoặc đảo hai lần | Kiểm tra dòng Có, Nợ, đảo và công thức trên số chuẩn hóa |
| Dùng số chứng từ đơn lẻ làm khóa | Xóa nhầm chứng từ khác công ty/hệ thống | Dùng khóa đủ theo provider và grain |
| Nối mô tả nhiều dòng rồi SUM | Nhân số tiền dù distinct key vẫn đúng | Kiểm soát cardinality, ngôn ngữ, hiệu lực và grain |
| Trung bình tỷ lệ của công ty | Tỷ lệ tổng sai | Tính lại tỷ lệ từ tổng tử và tổng mẫu |
| Cho phép sai số lớn trên doanh thu | Che mất một dòng sai hoặc thiếu | Tách ngưỡng theo loại đo; số nguyên của R0 khớp tuyệt đối |
| So hai run khác snapshot hoặc khác quyền | Kết luận nhầm lỗi mô hình | Xác minh hợp đồng và độ mới trước khi phân tích chênh lệch |
| Coi không có quyền là doanh thu bằng 0 | Báo cáo sai ý nghĩa và bỏ lọt lỗ hổng | Ghi rõ denied/không dữ liệu theo yêu cầu; kiểm tra cả tổng và xuất |

## Bài thực hành

Các bài dưới đây độc lập, không cộng kết quả của bài này vào bài khác. Có thể giải trên bảng tính hoặc giấy; chỉ chạy trên tenant khi đã có môi trường và quyền phù hợp.

### Bài 1: Tổng đúng có đủ không?

Bộ chuẩn R0 có chín khóa K1–K9 với doanh thu lần lượt `100, -100, 90, -15, 10, 80, 30, -30, 25` triệu VND. Năm dòng đầu thuộc A100, bốn dòng sau thuộc B200. K1/K3/K6/K7/K9 thuộc nhóm ghi nhận, K2/K8 thuộc nhóm đảo, K4 giảm, K5 tăng.

Quan sát kiểm thử chỉ có K3–K9 và tổng hiển thị 190 triệu. Hãy nộp: tập khóa thiếu, tổng theo công ty, tổng nhóm ghi nhận/đảo và quyết định nghiệm thu có lý do. Không được sửa bộ chuẩn để khớp quan sát.

### Bài 2: Phân biệt lỗi nối với lỗi công thức

Báo cáo có doanh thu A100 = 85 triệu, B200 = 105 triệu. Kế hoạch là A100 = 100 triệu, B200 = 70 triệu, mỗi công ty một dòng kế hoạch tháng. Có năm dòng doanh thu của A100 và bốn dòng của B200. Sau nối ở mức dòng doanh thu, báo cáo hiển thị kế hoạch tổng 780 triệu và hoàn thành 24,36%.

Hãy nộp: phép tính tạo ra 780, grain cần dùng cho hai vế, tổng kế hoạch/tỷ lệ đúng và một kiểm tra chống hồi quy. Giải thích vì sao lấy trung bình 85% và 150% cũng không sửa được lỗi.

### Bài 3: Mốc chốt và loại ngày

Bộ đã đóng băng S0 có doanh thu 60 triệu, chỉ tính Posting Date trong tháng 11, ledger0L, đã hạch toán trước 01/12 lúc 08:00 UTC+07:00. Ba chứng từ bổ sung độc lập: C1 giảm 4 triệu, Posting Date 29/11, được hạch toán và thu nhận lúc 09:00 ngày 01/12; C2 tăng 6 triệu, ngày chứng từ 30/11 nhưng Posting Date 01/12, đã sẵn có trước 08:00; C3 tăng 3 triệu, Posting Date 30/11 nhưng ledger khác0L, đã sẵn có trước 08:00.

Hãy nộp: tổng S0, tổng S1 khi mở snapshot mới bao gồm C1 nhưng giữ nguyên điều kiện nghiệp vụ, và lý do loại C2/C3. Nêu vì sao chỉ lọc Posting Date không tái lập được snapshot S0 sau khi dữ liệu thay đổi.

### Bài 4: Số đúng nhưng có lộ dữ liệu không?

Một bộ chuẩn riêng có A100 = 40 triệu, B200 = 65 triệu. Quyền yêu cầu của tài khoản UA là chỉ xem A100, bao gồm giới hạn trên đường xuất dữ liệu. Màn hình UA hiện đúng 40 triệu, nhưng file xuất từ cùng tác vụ có cả A100 và B200, tổng 105 triệu.

Hãy nộp: kỳ vọng của UA, kết luận kiểm thử, bằng chứng cần giữ mà không chia sẻ vượt quyền, và phép thử chạy lại sau sửa. Không yêu cầu cấp thêm quyền B200 cho UA để làm cho file xuất thành “đúng”.

<details>
<summary>Tự đối chiếu lời giải bài tập</summary>

**Bài 1.** Thiếu K1 và K2. A100 vẫn 85, B200 vẫn 105, tổng190 triệu. Nhóm ghi nhận chỉ còn225, nhóm đảo -30. Không chấp nhận vì mất hai đóng góp hợp lệ; net effect bằng0 không xóa yêu cầu truy vết và đầy đủ.

**Bài 2.** Kế hoạch bị lặp `5 × 100 + 4 × 70 = 780`. Đưa thực tế và kế hoạch về công ty × tháng, xác nhận một giá trị kế hoạch hợp lệ mỗi công ty/tháng. Tổng đúng170; tỷ lệ tổng `190/170`, tương đương `111,76470588…%`. Trung bình tỷ lệ117,5% không phải tỷ lệ tổng có trọng số theo kế hoạch. Kiểm tra hồi quy: thêm một dòng doanh thu hợp lệ vẫn không tự tăng kế hoạch của công ty đó.

**Bài 3.** S0 vẫn60 triệu; S1 =60-4=56 triệu. C2 nằm ngoài Posting Date tháng11; C3 sai ledger. C1 có ngày hạch toán cũ nhưng chỉ tồn tại trong phạm vi dữ liệu sau mốc chốt. Cần snapshot hoặc cơ chế tái lập tương ứng, không chỉ bộ lọc ngày hạch toán.

**Bài 4.** UA chỉ được40 triệu và các dòng thuộc A100. Màn hình đạt số liệu nhưng kiểm thử tổng thể không đạt do đường xuất làm lộ B200. Giữ mã run, loại tác vụ và bằng chứng trong nơi chỉ người kiểm tra có quyền truy cập; báo cáo hạn chế không đính kèm dòng B200 cho UA. Sau sửa chạy lại màn hình, xuất và các đường liên quan trong phạm vi đã duyệt, đồng thời xác nhận người có quyền hai công ty vẫn nhận105 triệu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao Check thành công và Preview có dữ liệu vẫn chưa đủ ký nghiệm thu?
2. Truy vấn trả hai dòng công ty trong khi bộ chuẩn có chín khóa. Có thể kết luận thiếu bảy dòng không?
3. Khi tổng190 vẫn khớp, phép kiểm tra nào phát hiện mất K1/K2?
4. Vì sao lượt chạy của U-A không được so với tổng190 của U-AB?
5. Với một số đo có ngoại tệ, cần chốt gì trước khi quy định sai số?

<details>
<summary>Đáp án và giải thích</summary>

1. Chúng chưa chứng minh tập đóng góp, phạm vi, công thức và quyền khớp hợp đồng nghiệp vụ. Cần kỳ vọng độc lập và bằng chứng thực thi đúng phiên bản.
2. Không. Hai dòng là grain công ty × tháng; chín khóa là grain đóng góp nguồn. Phải kiểm tra tập đóng góp ở đường chi tiết được hỗ trợ và cho phép.
3. So tập khóa và tổng nhóm. K1/K2 vắng mặt; nhóm ghi nhận giảm100 và nhóm đảo tăng100 về phía0 dù net tổng không đổi.
4. U-A có phạm vi A100, kỳ vọng85 triệu. Tổng190 thuộc quyền hai công ty; dùng sai tập kỳ vọng biến hạn chế đúng thành lỗi giả.
5. Vai trò trường tiền, đồng tiền nguồn/đích, loại và ngày tỷ giá, grain/thứ tự quy đổi-tổng hợp, cách làm tròn và ngưỡng riêng theo số đo. Không dùng sai số để chấp nhận khóa thiếu/thừa.

</details>

## Checklist nghiệm thu

- [ ] Đã ghi mục đích số đo: phát sinh, số dư hay một đại lượng khác.
- [ ] Đã nhận diện query, provider, phiên bản, hệ thống, client và release.
- [ ] Đã khóa snapshot/mốc thu nhận và xác nhận dữ liệu nguồn đủ theo phạm vi.
- [ ] Đã chốt ledger, thời gian, biến thể kỳ, trạng thái và tài khoản liên quan.
- [ ] Đã ghi đúng vai trò tiền tệ, quy tắc dấu, đơn vị và sai số từng loại đo.
- [ ] Đã tính kỳ vọng độc lập trước khi đối chiếu kết quả truy vấn.
- [ ] Đã lưu giá trị tham số và bộ lọc có hiệu lực của run.
- [ ] Đã chứng minh tập đóng góp không thiếu, không thừa, không bị nhân dòng sai grain.
- [ ] Đã đối chiếu công ty, nhóm nghiệp vụ và tổng chung, gồm cặp bù trừ.
- [ ] Đã tính công thức tại chi tiết và tổng; xử lý rõ mẫu số0 nếu có.
- [ ] Đã kiểm tra quyền trên những đường hiển thị/truy vết/xuất thuộc phạm vi bàn giao.
- [ ] Đã lưu bằng chứng đúng quyền, quyết định có phạm vi và điều kiện chạy lại khi dữ liệu hoặc đối tượng đổi.

## 9. Tổng kết

Một lượt chạy đáng tin cần cùng lúc **đúng đối tượng, đúng phạm vi, đúng tập đóng góp, đúng phép tính và đúng quyền**. Bộ chứng từ nhỏ nhưng có cặp đảo, điều chỉnh, trường hợp loại trừ và nhiều công ty có giá trị hơn một bảng lớn chỉ có số dương. Chỉ chấp nhận khi các tiêu chí bắt buộc đều được chứng minh; tổng chung đúng không bù được thiếu chứng từ hay lộ dữ liệu.

## Tài liệu tham khảo

Tài liệu SAP chính thức dùng để tra cứu thao tác và ngữ nghĩa nền:

- [Creating Custom Queries — ABAP Platform](https://help.sap.com/docs/ABAP_PLATFORM_NEW/b5670aaaa2364a29935f40b16499972d/3f5b57166e584b108e1b3cba5bd08f0a.html?locale=en-US): phân biệt Check, Preview và Publish của ứng dụng được mô tả.
- [View Browser — SAP S/4HANA Cloud Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html): tìm CDS, nhận diện đối tượng và mở nội dung analytical query phù hợp.
- [CDS Views for General Ledger Accounting](https://help.sap.com/docs/r/0f69f8fb28ac4bf48d2b57b9637e81fa/LATEST/en-US/535accb2502d43369578f56a3a887a78.html): chọn nội dung theo phát sinh, số dư và phạm vi kế toán; cần đối chiếu release thực tế.
- [Using ABAP CDS Analytical Queries: Annotations Explained for BW Experts](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361385699.html): tham chiếu về số đo, tổng hợp, công thức, biến và tiền tệ trong ngữ cảnh được tài liệu mô tả.
- [Authorization Basics](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6aa39f1ac05441e5a23f484f31e477e7/3461653ff5cc4cb1b13e578cadc412bb.html): cơ sở phân biệt quyền truy cập và kiểm soát đọc dữ liệu.
- [Maintain Business Roles — SAP S/4HANA Cloud Public Edition](https://help.sap.com/docs/sap_s4hana_cloud/53e36b5493804bcdb3f6f14de8b487dd/8980ad05330b4585ab96a8e09cef4688.html): đối chiếu business catalog và hạn chế trong thiết kế quyền phù hợp edition.

Bộ R0, quy tắc nghiệm thu và các số liệu bài tập là thiết kế học tập trong bài, không phải kết quả thử nghiệm hoặc cam kết chức năng từ các tài liệu SAP. Với tài liệu dùng đường dẫn `LATEST`, chọn lại release tương ứng khi triển khai thật.
