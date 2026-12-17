# Kiểm tra làm mới, thông tin đăng nhập và giới hạn kết nối

> **Trọng tâm bài học:** Chứng minh bản dữ liệu đang được xem đã làm mới đúng danh tính, phạm vi, nội dung và mốc nguồn, thay vì tin vào một nút Refresh hoặc nhãn thành công. **Nguyên tắc cốt lõi:** Chỉ cập nhật lần nạp được chấp nhận sau khi đối chiếu khóa, giá trị và độ mới; lần thử mới không được làm mất lịch sử lỗi hoặc biến số cũ thành số mới.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt làm mới nguồn, mô hình, workbook và visual để xác định lớp bằng chứng còn thiếu.
2. Ghi riêng danh tính người xem, người đọc nguồn hiệu lực và chủ sở hữu vận hành mà không thu thập bí mật.
3. Đối chiếu hai snapshot bằng tập khóa, tần suất khóa, số tiền theo currency và giá trị từng dòng.
4. Tính tuổi nguồn và tuổi lần tải được chấp nhận từ các mốc có múi giờ; phân loại cũ, khác mốc và chưa biết độ mới.
5. Phân biệt timeout kết nối, timeout truy vấn, batch và ngân sách thử nội bộ trước khi đề nghị xử lý.
6. Lập hồ sơ khôi phục sau lỗi với ca thử lại, ngoại lệ và giới hạn kết luận rõ ràng.

Một báo cáo SAP vẫn có số sau khi làm mới thất bại không có nghĩa là nó vừa nhận được dữ liệu mới. Ngược lại, một lượt chạy báo thành công cũng chưa chứng minh báo cáo đã đọc đúng kỳ, đúng danh tính và đủ chứng từ. Công việc cần làm là nối bằng chứng của lần chạy với chính tập dữ liệu đang được người dùng xem.

Trong chương **Excel và BI ngoài SAP**, bài này tập trung vào nghiệm thu khả năng làm mới một đường tiêu thụ đã chọn. Đầu ra là hồ sơ trả lời được: dữ liệu hiện tại thuộc mốc nào; ai đọc nguồn; lần nào đã thực sự thay dữ liệu; có thiếu, thừa hoặc lặp dòng không; và giới hạn nào đang ngăn đường chạy đáp ứng yêu cầu. Đây không phải hướng dẫn cấp quyền, thu thập thông tin đăng nhập hay thay đổi cấu hình SAP sản xuất.

Toàn bộ mã công ty, chứng từ, lịch sử chạy, danh tính và ngưỡng nghiệp vụ dưới đây là **giả lập**. Không có mật khẩu, token, địa chỉ máy chủ thật hoặc lệnh kết nối hệ thống. Mã JavaScript chỉ kiểm tra các hằng số trong bài; chưa chạy Excel, connector, gateway hay SAP. Các tên trường là hợp đồng học tập, không phải tên kỹ thuật được cam kết của một bảng hoặc CDS view SAP.

## 1. Chốt điều gì được coi là một lần làm mới đạt

### 1.1. Bốn cửa kiểm tra độc lập

Đối với bộ báo cáo trong bài, một lần làm mới chỉ đủ điều kiện được dùng khi đi qua bốn cửa:

| Cửa | Câu hỏi cần trả lời | Bằng chứng không thể thay thế |
|---|---|---|
| Đường chạy | Đã chạy đúng mô hình, đối tượng nguồn và nơi vận hành chưa? | Tên/phiên bản mô hình, chế độ dữ liệu, mã kết nối được phê duyệt, máy chạy logic |
| Danh tính | Nguồn và lớp báo cáo áp dụng đúng phạm vi đã duyệt chưa? | Vai trò mô phỏng, phạm vi công ty, xác nhận danh tính hiệu lực, kết quả ca cấm |
| Nội dung | Khóa, số dòng, giá trị, đơn vị và chỉ tiêu có đầy đủ, nhất quán không? | So tập khóa hai chiều, tần suất khóa, tiền theo từng đồng tiền, mốc dữ liệu |
| Độ mới và vận hành | Dữ liệu đang hiển thị đủ mới và đường làm mới có thể vận hành không? | Mốc nguồn, lần tải thành công, phiên bản nhìn thấy, lịch sử lỗi, điều kiện thử lại |

Bốn cửa không bù trừ cho nhau. Kết nối rất nhanh nhưng dùng sai người đọc nguồn vẫn không đạt. Đúng tổng tiền nhưng thiếu một dòng bằng không vẫn chưa đủ. Dữ liệu đúng tại một thời điểm nhưng không có người chịu trách nhiệm sau khi lịch bị dừng cũng chưa phải đường vận hành đã nghiệm thu.

**Quy tắc của bài:** tách “lần chạy thành công kỹ thuật” khỏi “bản dữ liệu được chấp nhận nghiệp vụ”. Có thể ghi `TECHNICAL_SUCCESS / ACCEPTANCE_REJECTED` khi thao tác đọc đã kết thúc nhưng sai phạm vi hoặc không khớp nội dung.

### 1.2. Hồ sơ tối thiểu trước khi thử

Ghi các mục sau trên phiếu nghiệm thu, không sao chép bí mật vào phiếu:

- Nguồn SAP thuộc loại nào: BW Query, HANA calculation view, mô hình SAC hay đối tượng Datasphere được phép tiêu thụ.
- Đúng tên kỹ thuật/phiên bản đối tượng được chủ dữ liệu xác nhận; không thay ngầm bằng một bảng nội bộ.
- Đường tiêu thụ, ví dụ Excel qua add-in SAP hoặc Power BI qua connector HANA/BW; không ghi chung “kết nối SAP”.
- Chế độ dữ liệu của từng đối tượng: Import, DirectQuery hoặc mô hình upstream được truy vấn qua đường live tương ứng.
- Nơi chạy lượt kiểm: Desktop của người thử, dịch vụ qua gateway, hoặc phiên add-in.
- Danh tính đăng nhập ứng dụng, danh tính nguồn có hiệu lực và người sở hữu việc làm mới; ba mục này có thể khác nhau.
- Công ty, năm/kỳ, trạng thái, loại tiền, cấp chi tiết và snapshot kỳ vọng.
- Ngưỡng độ mới, giờ kiểm tra, múi giờ, cách xử lý dữ liệu cũ và đầu mối nhận ngoại lệ.
- Giới hạn đã xác minh theo đúng sản phẩm, connector, phiên bản và capacity; tách khỏi ngưỡng tự đặt của tổ chức.

Không cần một tài khoản mạnh hơn để điền phiếu. Nếu thiếu quyền đọc lịch sử hoặc thông tin danh tính, nhờ đầu mối được phép xác nhận đúng mục đó; ghi “chưa xác minh” thay vì tự mở rộng truy cập.

## 2. Phân biệt các lớp làm mới và ba loại thời gian

### 2.1. Cùng một nút Refresh, khác đối tượng được cập nhật

Với Power BI Import, bản dữ liệu trong semantic model là bản sao được nạp từ nguồn; xem lại biểu đồ không thay cho nạp lại bản sao đó. Với workbook SAC add-in, phải xét cả loại kết nối của mô hình SAC: làm mới workbook truy vấn dữ liệu đang có ở mô hình, không tự chứng minh luồng nhập từ SAP nguồn vào mô hình đã hoàn tất. Đây là hai chuỗi khác nhau cần lập bằng chứng riêng. Xem [Microsoft: Data refresh](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-data) và [SAP: Refreshing Your Table](https://learning.sap.com/courses/creating-workbooks-using-the-sap-analytics-cloud-add-in-for-microsoft-excel/refreshing-your-table_a1c5344d-6674-4392-a56e-80381e54135d).

| Lớp cần kiểm | Ví dụ tình huống học tập | Điều chưa thể suy ra |
|---|---|---|
| Nguồn SAP | Snapshot S2 đã được chủ nguồn công bố | Công cụ ngoài đã đọc được S2 |
| Mô hình trung gian | BW/Datasphere/SAC chứa bản đã được xác nhận | Workbook hoặc semantic model ngoài đã cập nhật |
| Bản nhập của công cụ ngoài | Bảng Import chứa đúng dữ liệu S2 | Mọi visual hoặc bảng khác đang cùng S2 |
| Bảng/công thức trong workbook | Một bảng đã được làm mới | Toàn bộ workbook đã cùng mốc |
| Màn hình/biểu đồ/ô tổng | Visual vừa được vẽ lại | Dữ liệu nền vừa được nạp từ SAP |
| Tệp đã lưu/xuất | Tệp vừa được lưu lúc 09:30 | Mốc nguồn bên trong là 09:30 |

Bảng này là cách tổ chức phép kiểm của bài, không phải khẳng định mọi sản phẩm có cùng chuỗi xử lý hoặc cơ chế giao dịch. Với hệ thống cụ thể, điền đúng các lớp thật sự tồn tại.

Power BI phân biệt các hoạt động dữ liệu và query cache trong lịch sử làm mới. Một bước đã xong không thay bằng chứng cho bước còn lại. Vì vậy, khi đọc lịch sử, ghi rõ đang xét hoạt động nào và bản dữ liệu nào được hiển thị, thay vì chép duy nhất nhãn tổng. Tài liệu [Data refresh](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-data) cũng cho thấy các pha có thể có kết quả khác nhau.

### 2.2. Workbook mở được chưa phải đang đọc số mới

Trong ngữ cảnh **SAP Analytics Cloud, add-in for Microsoft Excel**, workbook mở lại có thể hiển thị trạng thái đã lưu. Bài học [Opening a Workbook của SAP](https://learning.sap.com/courses/creating-workbooks-using-the-sap-analytics-cloud-add-in-for-microsoft-excel/opening-a-workbook_b9b36617-8d88-4375-8355-c3575c085415) yêu cầu đăng nhập và refresh để lấy dữ liệu hiện tại; phiên hết hạn có thể yêu cầu đăng nhập lại.

Không lấy tên add-in này để suy hành vi của SAP Analysis for Microsoft Office hoặc Power Query trong Excel. Trên phiếu, ghi chính xác sản phẩm và thao tác đã dùng.

SAP mô tả các phạm vi refresh riêng như toàn workbook, sheet, bảng hoặc hàm được chọn. Trong phiên bản có chức năng hiển thị Last Refresh, dấu thời gian ở bảng chỉ đổi khi lấy dữ liệu thành công; nếu refresh lỗi và dữ liệu cũ còn hiển thị, mốc đó không đổi. Khi nghiệm thu, xác minh tính năng có trên phiên bản đang dùng. Nguồn: [Refreshing Your Table](https://learning.sap.com/courses/creating-workbooks-using-the-sap-analytics-cloud-add-in-for-microsoft-excel/refreshing-your-table_a1c5344d-6674-4392-a56e-80381e54135d).

**Tình huống cần phân biệt:** bảng chi tiết được refresh nhưng ô chỉ tiêu tham chiếu một bảng khác chưa refresh. Đây là dấu hiệu hai đối tượng có thể khác mốc, không phải căn cứ kết luận hệ nguồn SAP sai.

### 2.3. Ba mốc thời gian trên hồ sơ

Bài này dùng ba mốc có ý nghĩa riêng:

| Mốc | Ý nghĩa trong fixture | Không được gọi nhầm thành |
|---|---|---|
| `SOURCE_AS_OF` | Ranh giới dữ liệu do chủ nguồn công bố cho snapshot | Ngày lớn nhất của chứng từ |
| `LAST_ACCEPTED_LOAD` | Thời điểm kết thúc lượt nạp mà nội dung đã qua đối chiếu | Lần bấm Refresh gần nhất |
| `OBSERVED_AT` | Thời điểm người thử kiểm bản dữ liệu đang được xem | Thời điểm dữ liệu được ghi nhận tại nguồn |

Ví dụ, chứng từ có ngày nghiệp vụ trong tháng 12 không có nghĩa chúng được cập nhật lúc 09:00. Một hồ sơ được tải lại lúc 09:05 vẫn có thể chứa snapshot có ranh giới nguồn 07:55.

Để tính độ mới tại một lớp, bài định nghĩa:

```text
DataAgeMinutes = OBSERVED_AT - SOURCE_AS_OF của bản đang hiển thị
AcceptedLoadAgeMinutes = OBSERVED_AT - LAST_ACCEPTED_LOAD
```

Hai hiệu chỉ có nghĩa khi đã chuẩn hóa múi giờ và đồng hồ. Nếu thiếu `SOURCE_AS_OF` đáng tin, ghi `FRESHNESS_UNKNOWN`. Không thay bằng thời gian hiện tại, thời gian mở tệp hoặc `MAX(POSTING_DATE)`.

Đây là hợp đồng giám sát của case, không phải tên measure hoặc công thức do SAP cung cấp sẵn.

## 3. Xác minh danh tính và đường chạy mà không thu thập bí mật

### 3.1. Tách ba danh tính

Một người mở báo cáo bằng tài khoản ứng dụng không tự chứng minh mọi truy vấn nguồn dùng tài khoản đó. Với mỗi đường chạy, cần xác nhận:

1. **Người xem:** ai tương tác với workbook hoặc báo cáo.
2. **Người đọc nguồn hiệu lực:** danh tính mà SAP dùng để áp dụng quyền khi dữ liệu được truy vấn/nạp.
3. **Chủ sở hữu vận hành:** người hoặc nhóm chịu trách nhiệm lịch, kết nối và xử lý lỗi.

Theo [Microsoft: SSO cho on-premises data gateway](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-sso-overview), identity của DirectQuery có SSO và identity của lượt refresh có SSO không được suy là giống nhau. Tài liệu phân biệt truy vấn theo người tương tác với refresh theo chủ semantic model trong cấu hình được hỗ trợ. Không mặc định chỉ cần bật “SSO” là mọi nguồn, mode và đường chạy đều truyền danh tính người xem.

Bài không hướng dẫn cấu hình SSO. Việc cần học là biết đòi đúng **bằng chứng danh tính** cho phép đối chiếu.

### 3.2. Desktop đạt, dịch vụ lỗi: không mâu thuẫn

Đối với HANA qua gateway, Microsoft yêu cầu thông tin máy chủ/cơ sở dữ liệu được ánh xạ nhất quán giữa Desktop và kết nối gateway; đường hoạt động của gateway có cấu hình nguồn riêng. Xem [Manage your data source — SAP HANA](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-enterprise-manage-sap).

Trong kiểm thử, không tự thử IP, alias hoặc cổng khác để “tìm cái chạy được”. Đề nghị quản trị viên đối chiếu mã kết nối/endpoint đã được phê duyệt. Ghi nhận sự khác nhau về driver, gateway host, danh tính và mode như các giả thuyết cần xác nhận, không kết luận một nguyên nhân duy nhất từ màn hình lỗi.

| Quan sát | Giả thuyết được phép nêu | Bằng chứng tiếp theo được phép yêu cầu |
|---|---|---|
| Desktop nạp S2, dịch vụ không bắt đầu | Đường chạy dịch vụ chưa sẵn sàng hoặc ánh xạ khác | Trạng thái gateway và ánh xạ kết nối do quản trị viên xác nhận |
| Desktop đọc A100, dịch vụ đọc thêm B200 | Danh tính/phạm vi nguồn hoặc cấu hình mô hình khác | Vai trò hiệu lực và tập khóa kỳ vọng cho đúng đường chạy |
| Dịch vụ xác thực được nhưng đọc đối tượng lỗi | Có thể thiếu quyền đối tượng, sai đối tượng hoặc thay đổi metadata | Mã lỗi đã che thông tin nhạy cảm và xác nhận quyền đọc cần thiết |
| Cả hai nạp thành công nhưng số khác nhau | Có thể khác snapshot, filter, cách tổng hợp hoặc quyền | Phiếu cùng điều kiện và bảng đối chiếu theo khóa |
| Đăng nhập ứng dụng thành công, refresh vẫn lỗi | Phiên ứng dụng không chứng minh credential nguồn hợp lệ | Kết quả kiểm kết nối của người quản trị đúng nguồn, không gửi bí mật |

Những mục này là cây giả thuyết, không phải quy trình vượt quyền. Nếu xuất hiện dữ liệu vượt phạm vi, dừng phân phối, giữ bằng chứng tối thiểu và báo đầu mối bảo mật/chủ dữ liệu; không tiếp tục đọc thêm để xem “còn lộ gì”.

### 3.3. Khi thông tin đăng nhập thay đổi hoặc phiên hết hạn

Thông báo lỗi xác thực chỉ đủ để phân loại ban đầu. Không mặc định lỗi do sai mật khẩu nếu chưa được người quản trị xác nhận.

Quy trình học tập:

- Ghi mã lần chạy, thời điểm, đường chạy và loại lỗi, đã loại bỏ token, cookie, chuỗi kết nối đầy đủ hoặc dữ liệu riêng tư.
- Xác nhận thông tin xác thực thuộc lớp nào: phiên add-in, kết nối Desktop hay kết nối do gateway quản lý.
- Yêu cầu người có trách nhiệm cập nhật hoặc tái xác thực trong giao diện bảo mật chính thức.
- Không nhận mật khẩu qua phiếu nghiệm thu, chat, ô Excel hoặc mã M.
- Sau khi được xác nhận đã xử lý, chạy lại đúng mẫu được phép và kiểm nội dung từ đầu.
- Ghi rõ lần thử mới; không sửa lịch sử lỗi cũ thành “thành công”.

Microsoft mô tả nơi kiểm lịch sử, trạng thái gateway và credential trong [Configure scheduled refresh](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-scheduled-refresh). Với kết nối gateway do quản trị viên quản lý, người kiểm thử không cần tự giữ credential nguồn.

## 4. Đọc đúng giới hạn kết nối trước khi đổi bất kỳ cấu hình nào

### 4.1. Mỗi giới hạn có một lớp và một đơn vị

| Loại giới hạn | Điều cần xác minh | Sai lầm dễ mắc |
|---|---|---|
| Thời gian mở kết nối | Connector/driver chờ thiết lập phiên bao lâu | Tăng thời gian truy vấn để sửa lỗi không mở được phiên |
| Thời gian chạy lệnh | Một câu truy vấn được phép chạy bao lâu | Nghĩ nó bao gồm mọi thời gian của cả refresh |
| Thời gian/nguồn lực của job | Quy tắc của dịch vụ/capacity cho lượt xử lý | Suy từ timeout Desktop rằng dịch vụ cũng cho cùng khoảng |
| Số phiên hoặc truy vấn đồng thời | Cấu hình client, capacity, gateway và nguồn đã được duyệt | Tăng số phiên để “né hàng đợi”, làm SAP nguồn nặng hơn |
| Kích thước/kết quả trung gian | Dòng, cột, bộ nhớ hoặc giới hạn phản hồi của đúng giao diện | Coi preview vài dòng là bằng chứng toàn bộ kết quả |
| Kích thước batch | Số dòng mỗi lần lấy, không phải tổng độ phủ | Lấy một batch rồi gọi là đủ báo cáo |
| Lịch làm mới | Tần suất, resource window và trạng thái lịch | Có lịch được lưu nghĩa là mọi lần đã chạy đúng giờ |
| Phạm vi đối tượng refresh | Workbook/sheet/table/model/partition cụ thể | Bảng này xong nghĩa là mọi bảng đều cùng mốc |

Không gộp các giới hạn này thành một con số “timeout SAP”. Khi hai tài liệu khác lớp, chúng có thể cùng đúng mà không cho cùng ngưỡng.

### 4.2. Một ví dụ có số từ tài liệu, không phải cấu hình đề nghị

Tại thời điểm tra cứu, tài liệu hàm [`SapHana.Database` của Microsoft](https://learn.microsoft.com/en-us/powerquery-m/saphana-database) mô tả mặc định `ConnectionTimeout` là 15 giây và `CommandTimeout` là 10 phút. Mục đầu liên quan chờ thiết lập kết nối; mục sau liên quan câu truy vấn phía máy chủ. Đây không phải lời bảo đảm một refresh dịch vụ được chạy đủ 10 phút hoặc một SLA hiệu năng.

Khi lập phiếu thực tế, ghi phiên bản và giá trị quan sát/cấu hình đã được quản trị viên xác nhận. Bài không đề nghị tăng hai giá trị này. Nếu cần thay đổi, phải có phân tích nguyên nhân, đánh giá tải và phê duyệt riêng.

Một khác biệt quan trọng khác: connector HANA trong Power Query dùng driver ODBC và có điều kiện theo host; khả năng trong Power BI không được mặc định có nguyên vẹn trong Excel hoặc Power Query Online. Nguồn: [SAP HANA database connector](https://learn.microsoft.com/en-us/power-query/connectors/sap-hana/overview).

### 4.3. Batch không phải ranh giới hoàn tất

Trong Implementation 2.0 của connector SAP BW, Microsoft mô tả `BatchSize` là số dòng lấy mỗi lần của một MDX statement và nêu đánh đổi giữa số lần gọi với bộ nhớ phía BW. Không coi thay đổi batch là cách sửa nghĩa của báo cáo. Xem [SAP BW implementation details](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/implementation-details).

Trong fixture của bài, nếu một harness giả lập chỉ trả 3 dòng đầu trong 8 dòng hợp lệ, đó là **đầu ra chưa đầy đủ**, dù cả 3 dòng đều đúng. Phải có cơ chế hoàn tất phù hợp giao diện và kiểm độ phủ toàn bộ. Không tự chia dữ liệu thành nhiều yêu cầu để vượt giới hạn hoặc bỏ qua chính sách nguồn.

### 4.4. DirectQuery không xóa mọi vấn đề độ mới

Tài liệu [DirectQuery in Power BI](https://learn.microsoft.com/en-us/power-bi/connect-data/desktop-directquery-about) nêu vai trò của cache, việc truy vấn lại và khả năng các visual được thực thi ở các thời điểm khác nhau. Vì vậy, không coi tên mode là bằng chứng rằng mọi ô trên trang cùng một snapshot. Nhu cầu chốt số tại một thời điểm phải được thiết kế và kiểm chứng riêng.

Các ngưỡng về số kết nối, kết quả trung gian hoặc thời gian truy vấn trong dịch vụ phụ thuộc ngữ cảnh sản phẩm/capacity. Phiếu phải dẫn tài liệu đúng lớp và cấu hình hiện hành; không lấy một mặc định Desktop áp dụng cho toàn tổ chức.

Trong bài, `2 lượt thử đang hoạt động` và `120 giây quan sát một ca` chỉ là **ngưỡng kiểm thử nội bộ giả lập**, không phải giới hạn SAP hay Microsoft. Vượt ngưỡng này nghĩa là dừng ca theo kế hoạch đã chốt và chuyển người phụ trách, không kết luận nguồn đã chạm một giới hạn nhà cung cấp.

## 5. Bộ dữ liệu và hợp đồng kiểm chứng RF-08

### 5.1. Phạm vi dùng chung

Báo cáo RF-08 đọc số tiền bán hàng có dấu từ một đối tượng nguồn giả lập. Quy ước:

- Một dòng đại diện cho một dòng chứng từ; mã `L01`… chỉ giúp người học đọc bảng.
- Khóa nghiệp vụ gồm `SOURCE, CLIENT, COMPANY, FISCAL_YEAR, DOCUMENT, ITEM`.
- Mọi dòng trong fixture cùng `SOURCE=SYN` và `CLIENT=100`.
- Năm báo cáo `2026`, kỳ tài chính `012`, chỉ `POSTED`; không suy kỳ từ tháng máy tính.
- `U_A` chỉ được đọc `A100`. `U_AB` được phê duyệt cho `A100` và `B200` nhưng **không dùng thay U_A** khi nghiệm thu báo cáo A100.
- `C300` ngoài phạm vi cả hai persona; có dữ liệu ranh giới trong fixture để thiết kế ca cấm.
- `AMOUNT` và `COST` là số đã biết theo đồng tiền giao dịch; không quy đổi hoặc cộng EUR với USD.
- Giá trị âm là chứng từ giảm trừ trong case; không bỏ dấu. Dòng bằng 0 là dữ liệu có thật.
- `S1` và `S2` là hai tập dữ liệu hoàn chỉnh ở hai mốc; **S2 không phải gói delta để append lên S1**.
- Tất cả ca lỗi là biến thể độc lập từ snapshot được nêu, không cộng dồn.

Việc một dòng tồn tại trong fixture không cho phép truy vấn dữ liệu thật của một công ty khác. Ca cấm được tính từ bảng tổng hợp này; khi triển khai thật, kỳ vọng ngoài phạm vi phải do chủ dữ liệu xác nhận bằng phương thức được phép.

### 5.2. Snapshot S1 có 12 dòng nguồn

| ROW_ID | COMPANY | FISCAL_YEAR | PERIOD | DOCUMENT | ITEM | STATE | CUR | AMOUNT | COST |
|---|---|---:|---|---|---|---|---|---:|---:|
| L01 | A100 | 2026 | 012 | D01 | 10 | POSTED | EUR | 100.00 | 60.00 |
| L02 | A100 | 2026 | 012 | D01 | 20 | POSTED | EUR | 50.00 | 30.00 |
| L03 | A100 | 2026 | 012 | D02 | 10 | POSTED | EUR | -20.00 | -12.00 |
| L04 | A100 | 2026 | 012 | D03 | 10 | POSTED | EUR | 0.00 | 0.00 |
| L05 | A100 | 2026 | 012 | D04 | 10 | POSTED | EUR | 80.00 | 48.00 |
| L06 | A100 | 2026 | 012 | D05 | 10 | POSTED | USD | 40.00 | 20.00 |
| L07 | B200 | 2026 | 012 | D06 | 10 | POSTED | EUR | 200.00 | 140.00 |
| L08 | B200 | 2026 | 012 | D07 | 10 | POSTED | EUR | -50.00 | -35.00 |
| L09 | A100 | 2026 | 011 | D08 | 10 | POSTED | EUR | 30.00 | 18.00 |
| L10 | A100 | 2026 | 012 | DX1 | 10 | DRAFT | EUR | 999.00 | 600.00 |
| L11 | C300 | 2026 | 012 | DX2 | 10 | POSTED | EUR | 700.00 | 420.00 |
| L12 | A100 | 2025 | 012 | DX3 | 10 | POSTED | EUR | 25.00 | 15.00 |

`U_A` trong phạm vi chính có `L01–L06`: 6 dòng, 6 khóa dòng và 5 khóa chứng từ. Chỉ trong nhóm EUR có 5 dòng/4 chứng từ; USD có 1 dòng/1 chứng từ. Các số chứng từ phải đếm theo khóa đầy đủ, không cộng bừa distinct qua các nhóm có thể chồng lấn ở nguồn khác.

### 5.3. Snapshot S2 giữ nguyên S1 và có ba chứng từ mới

| ROW_ID | COMPANY | FISCAL_YEAR | PERIOD | DOCUMENT | ITEM | STATE | CUR | AMOUNT | COST |
|---|---|---:|---|---|---|---|---|---:|---:|
| L13 | A100 | 2026 | 012 | D09 | 10 | POSTED | EUR | -40.00 | -24.00 |
| L14 | A100 | 2026 | 012 | D10 | 10 | POSTED | EUR | 120.00 | 72.00 |
| L15 | B200 | 2026 | 012 | D11 | 10 | POSTED | EUR | 50.00 | 35.00 |

Không sửa chứng từ cũ trong ví dụ này. L13 là chứng từ giảm trừ mới và L14 là chứng từ mới riêng; chỉ quan hệ liên kết đã được hợp đồng nguồn xác nhận mới cho phép diễn giải một nghiệp vụ đảo cụ thể. Bài chỉ dùng dấu và khóa để kiểm số, không suy quy trình kế toán thật từ tên D09.

Sau lọc, `U_A/S2` phải có `L01–L06, L13, L14`: 8 dòng/8 khóa dòng/7 chứng từ. `U_AB/S2` có thêm L07/L08/L15: 11 dòng/11 khóa dòng/10 chứng từ.

### 5.4. Số kiểm soát chuẩn theo đồng tiền

`PROFIT = AMOUNT - COST`. `MARGIN = SUM(PROFIT) / SUM(AMOUNT)` nếu mẫu số khác 0; dùng kết quả chưa làm tròn để tính, chỉ định dạng tỷ lệ khi hiển thị.

| Snapshot / phạm vi | Nhóm | Dòng | Chứng từ | AMOUNT | COST | PROFIT | MARGIN |
|---|---|---:|---:|---:|---:|---:|---:|
| S1 / U_A | A100 / EUR | 5 | 4 | 210.00 | 126.00 | 84.00 | 40.0000% |
| S1 / U_A | A100 / USD | 1 | 1 | 40.00 | 20.00 | 20.00 | 50.0000% |
| S2 / U_A | A100 / EUR | 7 | 6 | 290.00 | 174.00 | 116.00 | 40.0000% |
| S2 / U_A | A100 / USD | 1 | 1 | 40.00 | 20.00 | 20.00 | 50.0000% |
| S1 / U_AB, phần B200 | B200 / EUR | 2 | 2 | 150.00 | 105.00 | 45.00 | 30.0000% |
| S2 / U_AB, phần B200 | B200 / EUR | 3 | 3 | 200.00 | 140.00 | 60.00 | 30.0000% |

A100/EUR tăng `-40 + 120 = 80` giữa hai snapshot, chi phí tăng `-24 + 72 = 48`. Tỷ lệ vẫn 40%, nên **tỷ lệ không đổi không chứng minh đã làm mới**. USD cũng không đổi, nên một thẻ USD đúng không chứng minh mọi nhóm là S2.

Ở S2, tổng EUR của U_AB là `290 + 200 = 490`; không phải chuẩn A100. Báo cáo A100 chứa 490 EUR dưới đường đọc chưa được duyệt là sai phạm vi, không phải “đã lấy số mới đầy đủ hơn”.

### 5.5. Hợp đồng thời gian riêng của case

Mọi thời gian sau cùng ngày **17/12/2026, UTC+07:00**, đồng hồ giả lập nhất quán:

| Snapshot | SOURCE_AS_OF | Nguồn công bố sẵn sàng | LAST_ACCEPTED_LOAD mẫu |
|---|---|---|---|
| S1 | 07:55 | 08:00 | 08:05 |
| S2 | 08:55 | 09:00 | 09:05 |

`SOURCE_AS_OF` là ranh giới do publisher của snapshot xác nhận cho fixture, không phải giờ trên dòng chứng từ. Case quy định báo cáo được dùng bình thường khi `DataAgeMinutes <= 45` và các cửa nội dung/quyền đều đạt.

Tại 09:30:

- Hiển thị S1: độ tuổi nguồn `95 phút`; đã quá ngưỡng.
- Hiển thị S2: độ tuổi nguồn `35 phút`; đạt ngưỡng.
- S1 với nhãn “làm mới lúc 09:25”: vẫn 95 phút nếu chưa có S2; nhãn tự đổi không làm dữ liệu mới hơn.
- Không biết snapshot nào đang hiển thị: `FRESHNESS_UNKNOWN`, không chọn mốc có lợi hơn.
- Dù đã đạt lúc 09:30, S2 sẽ vượt 45 phút sau 09:40 nếu không có mốc mới. Đây là hợp đồng bài tập, không phải quy định sản phẩm.

## 6. Tự kiểm fixture bằng một chương trình không có kết nối mạng

Đoạn JavaScript sau chỉ giữ các hằng số của bảng. Nó không dùng file, API, credential hay driver SAP. Có thể đọc bằng tay hoặc chạy trong môi trường JavaScript được phép; kết quả là oracle cho fixture, **không phải kiểm thử connector**.

Các số tiền dùng **cent nguyên**; không dùng phép tính số thực để quyết định chênh một cent. Khóa giữ từng thành phần trong mảng JSON thay vì nối chuỗi không có phân cách an toàn. Hai tập không được so tiền trước khi xác nhận khóa không null và không trùng.

```javascript
"use strict";

const make = (id, company, year, period, document, item, state,
              currency, amountCents, costCents) => ({
  id, source: "SYN", client: "100", company, year, period,
  document, item, state, currency, amountCents, costCents
});

const S1 = [
  make("L01","A100",2026,"012","D01","10","POSTED","EUR", 10000, 6000),
  make("L02","A100",2026,"012","D01","20","POSTED","EUR",  5000, 3000),
  make("L03","A100",2026,"012","D02","10","POSTED","EUR", -2000,-1200),
  make("L04","A100",2026,"012","D03","10","POSTED","EUR",     0,    0),
  make("L05","A100",2026,"012","D04","10","POSTED","EUR",  8000, 4800),
  make("L06","A100",2026,"012","D05","10","POSTED","USD",  4000, 2000),
  make("L07","B200",2026,"012","D06","10","POSTED","EUR", 20000,14000),
  make("L08","B200",2026,"012","D07","10","POSTED","EUR", -5000,-3500),
  make("L09","A100",2026,"011","D08","10","POSTED","EUR",  3000, 1800),
  make("L10","A100",2026,"012","DX1","10","DRAFT", "EUR", 99900,60000),
  make("L11","C300",2026,"012","DX2","10","POSTED","EUR", 70000,42000),
  make("L12","A100",2025,"012","DX3","10","POSTED","EUR",  2500, 1500)
];

const S2 = [
  ...S1,
  make("L13","A100",2026,"012","D09","10","POSTED","EUR", -4000,-2400),
  make("L14","A100",2026,"012","D10","10","POSTED","EUR", 12000, 7200),
  make("L15","B200",2026,"012","D11","10","POSTED","EUR",  5000, 3500)
];

const companies = { U_A: ["A100"], U_AB: ["A100","B200"] };

function scope(rows, persona) {
  if (!Object.hasOwn(companies, persona)) throw new Error("UNKNOWN_PERSONA");
  return rows.filter(r =>
    r.source === "SYN" && r.client === "100" &&
    companies[persona].includes(r.company) &&
    r.year === 2026 && r.period === "012" && r.state === "POSTED"
  );
}

function parts(r) {
  return [r.source, r.client, r.company, r.year, r.document, r.item];
}
function key(r) { return JSON.stringify(parts(r)); }
function docKey(r) { return JSON.stringify(parts(r).slice(0, -1)); }

function validate(rows) {
  const seen = new Set();
  for (const r of rows) {
    if (parts(r).some(v => v === null || v === undefined || v === "")) {
      throw new Error("MISSING_KEY");
    }
    if (seen.has(key(r))) throw new Error("DUPLICATE_KEY");
    seen.add(key(r));
    if (!Number.isSafeInteger(r.amountCents) ||
        !Number.isSafeInteger(r.costCents)) throw new Error("INVALID_AMOUNT");
    if (!r.currency) throw new Error("MISSING_CURRENCY");
  }
}

function controls(rows) {
  validate(rows);
  const groups = new Map();
  for (const r of rows) {
    const gk = JSON.stringify([r.company, r.currency]);
    if (!groups.has(gk)) groups.set(gk, {
      company: r.company, currency: r.currency,
      rows: 0, docs: new Set(), amount: 0, cost: 0
    });
    const g = groups.get(gk);
    g.rows += 1;
    g.docs.add(docKey(r));
    g.amount += r.amountCents;
    g.cost += r.costCents;
    if (!Number.isSafeInteger(g.amount) || !Number.isSafeInteger(g.cost)) {
      throw new Error("SUM_OUT_OF_SAFE_RANGE");
    }
  }
  return [...groups.values()].map(g => ({
    company: g.company, currency: g.currency, rows: g.rows,
    documents: g.docs.size, amountCents: g.amount, costCents: g.cost,
    profitCents: g.amount - g.cost,
    margin: g.amount === 0 ? null : (g.amount - g.cost) / g.amount
  })).sort((a,b) =>
    JSON.stringify([a.company,a.currency]).localeCompare(
      JSON.stringify([b.company,b.currency])
    )
  );
}

function compare(expected, actual) {
  validate(expected);
  validate(actual);
  const e = new Map(expected.map(r => [key(r), r]));
  const a = new Map(actual.map(r => [key(r), r]));
  const missing = [...e.keys()].filter(k => !a.has(k));
  const extra = [...a.keys()].filter(k => !e.has(k));
  const fields = ["period","state","currency","amountCents","costCents"];
  const changed = [...e.keys()].filter(k =>
    a.has(k) && fields.some(f => e.get(k)[f] !== a.get(k)[f])
  );
  return { missing, extra, changed,
    pass: missing.length === 0 && extra.length === 0 && changed.length === 0 };
}

const expectedA = scope(S2, "U_A");
const missingZero = expectedA.filter(r => r.id !== "L04");
const replayed = [...scope(S1, "U_A"), ...expectedA];

console.log("S1_U_A", controls(scope(S1,"U_A")));
console.log("S2_U_A", controls(expectedA));
console.log("S2_U_AB", controls(scope(S2,"U_AB")));
console.log("MISSING_ZERO", compare(expectedA, missingZero));
console.log("WIDER_SCOPE", compare(expectedA, scope(S2,"U_AB")));

try { controls(replayed); }
catch (err) { console.log("REPLAY_GUARD", err.message); }
```

Hàm `scope` là **bộ chọn dữ liệu để tính kỳ vọng từ fixture đã công khai**, không mô phỏng một hệ thống phân quyền an toàn. Không đưa hàm này lên client rồi coi bộ lọc là thay thế cho bảo vệ dữ liệu nguồn hoặc lớp báo cáo.

Kết quả cần đọc:

- `S1_U_A` có nhóm EUR 21000 cent/12600 cent và USD 4000/2000.
- `S2_U_A` có nhóm EUR 29000/17400 và USD 4000/2000.
- `MISSING_ZERO` có một khóa thiếu dù tổng EUR vẫn 29000 cent.
- `WIDER_SCOPE` có ba khóa thừa, tương ứng L07/L08/L15 của B200.
- `REPLAY_GUARD` báo `DUPLICATE_KEY`; không in một bộ tổng rồi gọi là dữ liệu hợp lệ.

Oracle cố ý không “sửa” bản sao, không tự lấp NULL và không tự loại dữ liệu thừa. Mục tiêu là phát hiện bằng chứng không đạt trước khi ai đó quyết định cách khắc phục.

## 7. Đọc lịch sử chạy cùng bản dữ liệu đang được xem

### 7.1. Các ca độc lập, không phải nhật ký một hệ thống thật

Bảng sau giả định bản được chấp nhận ban đầu là S1 lúc 08:05. Mỗi dòng là một ca thử độc lập; quan sát mô tả do harness học tập tạo ra, không phải cam kết sản phẩm luôn giữ hoặc thay dữ liệu theo cách đó.

| Ca | Quan sát giả lập sau khi nguồn công bố S2 | Bản quan sát được | Quyết định tại giờ kiểm của ca (mặc định 09:30) |
|---|---|---|---|
| RF01 | 09:02 refresh bị từ chối xác thực; 09:03 vẫn thấy bảng cũ | S1, 6 khóa A100, EUR 210, USD 40 | `STALE`; không đổi last accepted load |
| RF02 | 09:04 được xác nhận tái xác thực qua người quản trị; 09:05 lượt mới lấy đúng S2 | 8 khóa A100, EUR 290, USD 40 | Có thể đạt nếu đủ các cửa còn lại |
| RF03 | Lịch sử harness báo hoàn tất nhưng bản đọc vẫn S1 do chọn sai bản nguồn cố định | S1, EUR 210; lịch chạy mới không chứng minh nội dung mới | `TECHNICAL_SUCCESS / STALE` |
| RF04 | Bảng chi tiết S2, bảng KPI còn S1 vì ca chỉ refresh một bảng | Chi tiết EUR 290, KPI EUR 210 | `MIXED_OBJECT_VERSIONS`; chưa dùng chung |
| RF05 | Đường dịch vụ dùng phạm vi rộng hơn hợp đồng U_A | 11 khóa, EUR 490, USD 40, gồm B200 | `SCOPE_MISMATCH`; dừng phân phối |
| RF06 | Kết quả chỉ có 3 dòng đầu do harness chưa hoàn tất mọi phần | L01/L02/L03: EUR 130, không có USD | `INCOMPLETE_RESULT`; không dùng |
| RF07 | Tập đọc là S2 nhưng mất L04 bằng 0 | 7 khóa A100; EUR vẫn 290, USD 40 | `MISSING_KEY`; tổng khớp không cứu được |
| RF08 | Harness append cả bản đầy đủ S2 sau S1 | 14 dòng A100 nhưng 8 khóa; EUR 500, USD 80 | `DUPLICATE_KEY`; từ chối |
| RF09 | Lượt chạy vượt ngưỡng quan sát 120 giây của ca và chưa có kết quả được chấp nhận | Chưa có bản mới đã xác minh | `NOT_ACCEPTED_YET`; không tuyên bố lỗi timeout nhà cung cấp |
| RF10 | Đọc S2 đúng nhưng kiểm lúc 09:50 | Nội dung đúng; tuổi nguồn 55 phút | `STALE` theo ngưỡng 45 phút |

Các nhãn in hoa là **trạng thái nghiệm thu do bài định nghĩa**, không nhất thiết là nhãn lỗi có sẵn trong SAP, Excel hay Power BI.

Đặc biệt, RF04 là sự không nhất quán giữa các đối tượng nhìn thấy trong ca đã chỉ định. Không suy từ nó rằng một semantic model của Power BI luôn công bố nửa bảng sau khi refresh thất bại. Muốn nói về tính nguyên tử hoặc commit của cơ chế thật phải đọc tài liệu đúng API/mode và kiểm bằng chứng riêng.

### 7.2. Phân tích một ca xác thực mà không sửa lịch sử

Ở RF01, trước hết giữ hai bản ghi tách biệt:

```text
Attempt = RF01
StartedAt = 09:02:00+07:00
ObservedOutcome = xác thực không thành công theo thông báo mô phỏng
LastAcceptedSnapshot = S1
LastAcceptedLoad = 08:05+07:00
VisibleData = S1, không phải "S2 chưa đủ"
ObservedAt = 09:30+07:00
DataAge = 95 phút
Acceptance = STALE; không dùng như báo cáo hiện thời
```

Ở RF02, việc quản trị viên xác nhận tái xác thực không được coi là hoàn tất nghiệm thu. Phải thêm bản ghi lần chạy mới và kết quả khóa/tổng S2. Chỉ khi bản mới đạt, mới cập nhật `LAST_ACCEPTED_LOAD=09:05` trên hồ sơ case.

Nếu vẫn lỗi, không lặp thử với thông tin đăng nhập tùy ý. Chuyển đúng đầu mối cùng mã ca và thông báo đã che bí mật. Việc người dùng đăng nhập ứng dụng lại không được tự động tính là credential gateway đã được cập nhật.

### 7.3. Vì sao append sau retry nguy hiểm trong case này?

S1 và S2 là hai bản đầy đủ. Append tạo ra:

- S1/U_A: 6 dòng.
- S2/U_A: 8 dòng.
- Ghép nối hai bản: 14 dòng nhưng chỉ 8 khóa nghiệp vụ.
- EUR: `210 + 290 = 500`, không phải 290.
- USD: `40 + 40 = 80`, không phải 40.

Không sửa bằng `DISTINCT` trên số tiền vì L01 và một chứng từ khác có thể có cùng số hợp lệ. Không sửa bằng chia tổng cho 2 vì chỉ 6 khóa cũ lặp còn L13/L14 mới chỉ có một lần. Cũng không xóa tùy tiện cả chứng từ âm để làm tổng đẹp.

Đối với harness, một lần đọc lại **thay thế bản đầy đủ được xét**, rồi so với S2 độc lập; thao tác lại hai lần cho cùng một nội dung được chấp nhận. Đây là đặc tính mong muốn của hợp đồng thử nghiệm, không phải hướng dẫn tự thay cơ chế tải thật. Với đường delta hoặc incremental thật, phải dùng hợp đồng khóa, vùng cập nhật và dấu mốc riêng đã được phê duyệt.

### 7.4. Một tổng khớp còn che được lỗi gì?

Tạo biến thể độc lập từ `S2/U_A`:

- Đổi số tiền của L01 từ 100 thành 90 EUR.
- Đổi số tiền của L05 từ 80 thành 90 EUR.
- Giữ nguyên các dòng khác, chỉ thay `AMOUNT` trong phép kiểm.
- Tổng EUR vẫn 290; đủ 8 dòng và đủ mọi khóa.
- `compare` phải báo hai khóa thay đổi.

Vì vậy, cả số dòng, tập khóa lẫn tổng chung đều có thể đồng thời khớp mà giá trị từng dòng vẫn sai. Khi hợp đồng yêu cầu bảo toàn chi tiết, phải so các thuộc tính và số tiền trên từng khóa. Nếu báo cáo chỉ trả tổng hợp, cần lớp bằng chứng chi tiết được phép hoặc mức bảo đảm khác được ghi rõ; không tuyên bố đã so dòng khi không có dữ liệu để làm việc đó.

## 8. Thiết kế bộ thử có thể chạy lại và không gây tải vô ích

### 8.1. Sơ đồ quyết định kiểm thử

```mermaid
flowchart TD
    A["Chốt đường đọc, persona và snapshot kỳ vọng"] --> B["Xác nhận nguồn đã sẵn sàng và giới hạn ca"]
    B --> C["Thử một lượt trên mẫu tổng hợp được phép"]
    C --> D{"Lượt đọc kết thúc và có bằng chứng?"}
    D -->|"Chưa"| E["Ghi trạng thái chưa xác nhận và chuyển đầu mối"]
    D -->|"Có"| F["Kiểm danh tính và phạm vi"]
    F --> G{"Đúng phạm vi đã duyệt?"}
    G -->|"Không"| H["Dừng phân phối và giữ bằng chứng tối thiểu"]
    G -->|"Có"| I["So khóa, giá trị, currency và các đối tượng"]
    I --> J{"Nội dung đầy đủ, nhất quán?"}
    J -->|"Không"| K["Giữ ngoại lệ, chưa cập nhật last accepted"]
    J -->|"Có"| L["Tính tuổi nguồn của bản đang xem"]
    L --> M{"Đạt ngưỡng độ mới?"}
    M -->|"Không"| K
    M -->|"Có"| N["Ghi lần chấp nhận cùng giới hạn kết luận"]
```

Sơ đồ không tự kích hoạt hành động sửa quyền hay thay cấu hình. Nó chỉ xác định khi nào dừng và bằng chứng gì cần chuyển.

### 8.2. Ma trận nghiệm thu cho RF-08

| Mã | Đầu vào/điều kiện thử | Kết quả kỳ vọng của case |
|---|---|---|
| T01 | S1/U_A, phạm vi chính | L01–L06, 6 dòng/5 chứng từ, EUR 210 và USD 40 |
| T02 | S2/U_A, cùng hợp đồng | 8 dòng/7 chứng từ; EUR 290 và USD 40 |
| T03 | S2/U_AB được xét trong phiếu riêng | 11 dòng/10 chứng từ; A100/EUR 290, B200/EUR 200, A100/USD 40 |
| T04 | Ca U_A yêu cầu B200 bằng lựa chọn báo cáo trong harness | Không có khóa B200; bộ lọc không tạo quyền đọc mới |
| T05 | Từ S2/U_A bỏ L04 | Báo thiếu một khóa; tiền không đổi nhưng không đạt |
| T06 | Từ S2/U_A sửa L01 -10 và L05 +10 EUR | Báo hai khóa khác giá trị; tổng không đổi |
| T07 | Append hai snapshot đầy đủ | Chặn khóa trùng trước so tiền |
| T08 | Kết quả chỉ L01/L02/L03 | Thiếu 5 khóa so S2/U_A; không phải mẫu đã đủ |
| T09 | Làm mới bảng chi tiết nhưng KPI ở S1 | Từ chối kết luận đồng nhất workbook/bộ báo cáo |
| T10 | 09:30 quan sát S1 sau lỗi xác thực | STALE, tuổi nguồn 95 phút, last accepted vẫn 08:05 |
| T11 | 09:30 quan sát S2 đúng, lần được chấp nhận 09:05 | Tuổi nguồn 35 phút và tuổi lần tải 25 phút |
| T12 | 09:50 quan sát cùng S2 | Quá 45 phút; không tự đổi mốc |
| T13 | Phiếu thiếu timezone hoặc SOURCE_AS_OF | FRESHNESS_UNKNOWN; chưa tính một tuổi nguồn đáng tin |
| T14 | Lượt thử hết 120 giây theo ngưỡng nội bộ nhưng chưa có kết quả | Chưa chấp nhận; ghi đúng trạng thái quan sát, không giả định đã hủy ở nguồn |
| T15 | Sau xử lý xác thực, nạp lại cùng S2 hai lần theo hợp đồng bản đầy đủ | Hai kết quả nội dung giống nhau, không nhân chứng từ |
| T16 | Biến thể riêng: L14 thiếu AMOUNT | Chặn INVALID_AMOUNT/thiếu dữ kiện; không bù bằng 0 để công bố tổng |

Kết quả bảng là kỳ vọng; cột “thực tế”, bằng chứng và người xác nhận phải được điền khi chạy sandbox được phép. Không đánh dấu các kiểm thử connector PASS chỉ vì chương trình hằng số ở mục 6 chạy được.

### 8.3. Khi nào dừng, khi nào mới thử lại?

Dừng hoặc không khởi động lượt tiếp theo nếu:

- Nguồn chưa xác nhận snapshot mục tiêu sẵn sàng.
- Có lần chạy chưa rõ còn hoạt động hay không; không tạo thêm các lượt để “thử vận may”.
- Có dấu hiệu dùng sai danh tính, dữ liệu ngoài phạm vi hoặc bí mật trong thông báo.
- Hợp đồng khóa/currency thay đổi và chưa được chủ dữ liệu xác nhận.
- Ca vượt ngân sách thời gian/tải nội bộ hoặc giới hạn sản phẩm đã xác minh.
- Kết quả bị cắt, trùng khóa, thiếu giá trị hoặc khác mốc giữa các đối tượng.
- Lịch đã bị vô hiệu hoặc đường làm mới không thuộc phạm vi quản trị của người thử.

Sau khi đầu mối xác nhận điều kiện đã được xử lý, thử lại **một ca nhỏ đúng phạm vi**, gắn mã lần mới và kiểm lại toàn bộ cửa liên quan. Một lần mới thành công không xóa nhu cầu ghi nguyên nhân, lần lỗi cũ và nguy cơ tái diễn.

Không coi lời báo “đã dừng chờ” là bằng chứng câu lệnh phía nguồn đã hủy. Cần người vận hành được phép xác nhận trạng thái thật trước khi lên kế hoạch thử tiếp.

### 8.4. Lịch làm mới cần một chủ sở hữu

Theo [Configure scheduled refresh của Microsoft](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-scheduled-refresh), lịch có thể bị vô hiệu sau các lỗi liên tiếp hoặc lỗi không thể phục hồi cần sửa cấu hình; tần suất cho phép phụ thuộc license/capacity. Vì vậy, có lịch đã lưu không chứng minh đường chạy vẫn hoạt động. Người vận hành phải kiểm cả trạng thái lịch lẫn lịch sử.

Trong RF-08, phân công giả lập:

| Vai trò | Trách nhiệm | Không thuộc phạm vi |
|---|---|---|
| Chủ nguồn | Công bố snapshot, SOURCE_AS_OF và số kiểm soát | Sửa báo cáo để che chênh lệch |
| Chủ kết nối/gateway | Xác nhận ánh xạ, trạng thái đường chạy, vòng đời xác thực | Gửi bí mật qua phiếu đối soát |
| Chủ semantic model/workbook | Chốt object, mode, phạm vi refresh, cách giữ mốc | Lấy tài khoản rộng hơn để làm số khớp |
| Người nghiệm thu | So expected/observed, ghi ngoại lệ và giới hạn | Thay chính sách quyền hoặc tùy ý tăng giới hạn |
| Người sử dụng | Nhìn trạng thái hiện thời/cũ/chưa xác minh | Tự suy “mới” từ giờ mở tệp |

Đây là phân công đề xuất của case. Không gửi thông báo ra ngoài hoặc tạo lịch thật trong bài học. Việc triển khai cảnh báo phải theo kênh, người nhận và quyền đã được tổ chức chấp thuận.

## 9. Sản phẩm mẫu: hồ sơ bàn giao lần khôi phục RF02

Một hồ sơ đủ dùng không chỉ có ảnh “Refresh completed”. Hồ sơ RF02 giả lập gồm năm phần sau.

### 9.1. Nhận diện bản dữ liệu

```text
Case: RF-08 / RF02
Nguồn: đối tượng tổng hợp SYN được phép, không phải endpoint thật
Consumer: đường Import giả lập phục vụ báo cáo A100
Persona: U_A, chỉ A100
Phạm vi: FY2026 / 012 / POSTED, giữ currency
Snapshot kỳ vọng và quan sát: S2
SOURCE_AS_OF: 2026-12-17T08:55:00+07:00
Lần nạp qua đối chiếu: 2026-12-17T09:05:00+07:00
Thời điểm kiểm: 2026-12-17T09:30:00+07:00
```

### 9.2. Bảng bằng chứng nội dung và độ mới

| Kiểm tra | Kỳ vọng RF02 | Quan sát giả lập | Kết luận trong case |
|---|---|---|---|
| Danh tính/phạm vi | U_A, A100 | U_A, không B200/C300 | Khớp |
| Tập khóa | L01–L06/L13/L14 | Đủ 8 khóa, mỗi khóa một lần | Khớp |
| Chứng từ | 7 khóa chứng từ | 7 | Khớp |
| A100/EUR | 7 dòng, 6 chứng từ, 290/174/116 | Cùng giá trị | Khớp |
| A100/USD | 1 dòng, 1 chứng từ, 40/20/20 | Cùng giá trị | Khớp |
| So từng khóa | Không thiếu/thừa/khác trường kiểm | Không có ngoại lệ | Khớp |
| Các đối tượng dùng chung | Cùng S2 cho bảng và chỉ tiêu liên quan | Cùng S2 trong harness | Khớp |
| Tuổi nguồn | Không quá 45 phút | 35 phút | Đạt tại 09:30 |
| Tuổi lần tải | Ghi riêng, không thay tuổi nguồn | 25 phút | Đã ghi |
| Giới hạn kết luận | Chỉ chứng minh case hằng số | Chưa chạy connector/gateway/SAP | Chưa phải nghiệm thu sản xuất |

`290/174/116` trong bảng lần lượt là amount/cost/profit bằng EUR, không phải ba loại tiền.

### 9.3. Các quyết định và ngoại lệ còn phải bàn giao

Ba quyết định thiết kế quan trọng:

1. **Nguồn công bố mốc, consumer giữ mốc đó theo dữ liệu.** Điều này ngăn một lần thử mới làm dữ liệu cũ trông như mới. Nếu không có mốc nguồn đáng tin, không điền thay bằng giờ mở báo cáo.
2. **Nghiệm thu theo danh tính và đối tượng vận hành mục tiêu.** Desktop cá nhân chỉ chứng minh ca Desktop; đường dịch vụ cần bằng chứng riêng về identity, gateway và snapshot.
3. **Chỉ đổi last accepted sau khi đủ khóa, giá trị, quyền và độ mới.** Lỗi xác thực được xử lý không tự chứng minh nội dung S2 đã vào báo cáo. Lần thử và lần chấp nhận phải được lưu riêng.

Ngoại lệ phải chuyển rõ:

- Nếu chủ nguồn chỉ công bố S1 dù giờ đã qua 09:00, chưa kết luận connector hỏng; báo nguồn chưa sẵn sàng theo hợp đồng.
- Nếu nguồn là S2 nhưng một bảng còn S1, dừng kết luận nhất quán của bộ báo cáo; kiểm phạm vi refresh và đúng đối tượng được phép.
- Nếu dịch vụ hiện B200, không thu nhỏ bằng slicer rồi công bố “quyền đã đúng”; dừng phân phối và chuyển đầu mối quyền.
- Nếu chuẩn nghiệp vụ thay đổi về kỳ, trạng thái hoặc tiền tệ, lập baseline mới có phê duyệt; không nới dung sai để giữ PASS cũ.

### 9.4. Cách viết kết luận không vượt bằng chứng

Một kết luận đúng cho sản phẩm học tập:

> RF02 giả lập khớp S2 dưới phạm vi U_A: 8 dòng, 7 chứng từ, EUR 290 và USD 40; không có khóa thiếu, thừa hoặc khác giá trị. Tại 09:30, tuổi nguồn 35 phút đạt ngưỡng nội bộ 45 phút. Lỗi của RF01 vẫn được giữ trong lịch sử riêng. Chưa có kiểm thử Excel, connector, gateway hoặc SAP thật để kết luận đường vận hành đã đạt.

Một kết luận sai:

> Đã đăng nhập lại và thấy số, nên kết nối SAP đã hoạt động ổn định, dữ liệu thời gian thực và mọi người dùng đều đúng quyền.

Kết luận sai nhập ba việc chưa chứng minh vào một câu: độ ổn định qua thời gian, thời gian thực và quyền cho mọi người. Hồ sơ tốt chỉ khẳng định phạm vi đã có bằng chứng.

### 9.5. Điều kiện chấp nhận đầu-cuối

Hồ sơ RF02 ở trên kết hợp đầu vào S2 đã công bố, oracle mục 6, ma trận T01–T16 và bảng quan sát giả lập. Bốn cửa dưới đây quy định khi nào được giữ kết luận của hồ sơ; mỗi biến thể là một ca độc lập, không ghép các lỗi vào cùng lần thử.

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra và quyết định bắt buộc (Then) |
|---|---|---|
| S2/U_A, FY2026/012/POSTED, quan sát 09:30 và lần tải được đối chiếu lúc 09:05 | Kiểm từng cửa theo đúng đường chạy mô phỏng, so khóa rồi tính tuổi nguồn | Đúng 8 khóa/7 chứng từ, EUR 290/174/116 và USD 40/20/20, không thiếu/thừa/khác giá trị; tuổi nguồn 35 phút và tuổi lần tải 25 phút. Chấp nhận kết quả fixture tại thời điểm này, chưa xác nhận runtime |
| RF01 xác thực không thành công; bảng vẫn là S1 tại 09:30 | Đọc lịch sử lần thử cùng chính bản dữ liệu nhìn thấy | Giữ S1 và last accepted 08:05; tuổi nguồn 95 phút, STALE. Lần bấm mới hoặc nhãn giờ mới không được đổi trạng thái dữ liệu |
| RF08 nối bản đầy đủ S1/U_A và S2/U_A sau thử lại | Kiểm số lần xuất hiện của khóa trước so tiền | Chặn 14 dòng/8 khóa với DUPLICATE_KEY; không nhận EUR 500/USD 80 làm số mới, không chia tổng để sửa |
| Biến thể dịch vụ có thêm L07/L08/L15 hoặc một đối tượng vẫn S1 | So phạm vi riêng cho đường dịch vụ và snapshot của từng đối tượng | SCOPE_MISMATCH hoặc MIXED_OBJECT_VERSIONS theo bằng chứng; dừng chấp nhận/phân phối và chuyển đầu mối, không dùng slicer hay đổi nhãn để ép đạt |

Khi thử trên sandbox được phép, ghi kết quả thực cùng mã lần chạy mới bên cạnh kỳ vọng, không chép cột quan sát giả lập thành log thật. Nếu thiếu bằng chứng danh tính hoặc mốc nguồn, giữ cổng tương ứng ở trạng thái chưa xác minh dù các số tiền đã khớp.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Nguyên nhân / hệ quả trong RF-08 | Cách sửa đúng phạm vi |
|---|---|---|
| Dùng giờ bấm Refresh làm nhãn độ mới | Nhầm lần thử với mốc nguồn; S1 tại 09:30 vẫn 95 phút dù nhãn là 09:25 | Giữ SOURCE_AS_OF của bản thật, ghi lần thử riêng rồi tính lại tuổi nguồn |
| Chỉ xem một tỷ lệ không đổi | Tỷ lệ mất khả năng phân biệt snapshot: margin A100/EUR đều 40% ở S1 và S2 | So L13/L14 và amount EUR 210→290, không lấy một tỷ lệ định danh bản dữ liệu |
| Cộng EUR và USD để kiểm nhanh | Bỏ currency khỏi ngữ nghĩa làm tổng mất đơn vị và không đối chiếu được | Giữ nhóm currency cùng công thức; nhận EUR 290 và USD 40 riêng |
| Dùng Desktop thành công thay bằng chứng gateway | Hai đường có thể khác identity, host hoặc ánh xạ nên kết luận bị suy quá phạm vi | Kiểm đúng đường vận hành mục tiêu cùng quản trị viên, giữ trạng thái từng đường riêng |
| Thử lại liên tục khi chưa rõ lần trước còn chạy | Các lượt chồng nhau tăng tải và làm lịch sử khó ghép với dữ liệu | Xác nhận trạng thái, giới hạn số lượt và gắn mã lần mới trước khi thử tiếp |
| Append snapshot đầy đủ sau retry | Sáu khóa cũ bị nhân: 14 dòng/8 khóa, EUR 500 và USD 80 | Chặn khóa trùng và kiểm lại đúng hợp đồng bản đầy đủ; không tự thay cơ chế tải thật |
| Dùng DISTINCT tiền để xóa trùng | Khử giá trị thay vì khóa có thể xóa hai giao dịch hợp lệ cùng số tiền | So khóa và tần suất, khoanh vùng bước sinh bản sao; không vá bằng giá trị tiền |
| Bỏ dòng 0 để biểu đồ gọn | Lọc hiển thị bị dùng làm tập nghiệm thu: mất L04 nhưng tổng vẫn khớp | Tách hiển thị khỏi kiểm độ phủ; so đủ tám khóa S2/U_A trước kết luận |
| Chỉ refresh một bảng rồi xác nhận cả workbook | Phạm vi thao tác không bao phủ mọi đối tượng, chi tiết 290 nhưng KPI 210 | Lập danh sách đối tượng cần cùng snapshot và kiểm từng đối tượng sau lượt được phép |
| Thay tài khoản rộng quyền để hết lỗi | Đổi danh tính cũng đổi tập hợp lệ, đọc thêm B200 trái hợp đồng U_A | Dừng phân phối, xác minh quyền tối thiểu với đầu mối; không dùng U_AB thay chuẩn U_A |
| Tăng timeout hoặc batch ngay khi chậm | Chưa biết lớp đang chờ; thay cấu hình có thể tăng tải mà không sửa nguyên nhân | Phân loại lớp giới hạn, đối chiếu tài liệu/cấu hình và chuyển bằng chứng đã được phép |
| Sửa ô trạng thái lỗi thành thành công | Ghi đè lịch sử làm mất dấu lần thất bại và bản cũ còn hiển thị | Giữ RF01, ghi RF02 riêng; chỉ cập nhật last accepted sau toàn bộ cửa liên quan đạt |
| Thấy lịch đã lưu rồi bỏ qua trạng thái lịch | Lịch có thể bị dừng hoặc không còn chủ xử lý, nên lịch lưu không chứng minh đã chạy | Kiểm trạng thái, lịch sử, chủ sở hữu và kênh xử lý theo phạm vi được giao |
| Coi chương trình fixture chạy được là connector PASS | Oracle không thực thi đường xác thực/driver/gateway, nên không có bằng chứng runtime | Ghi riêng kết quả tính toán và ca sandbox chưa chạy, không công bố nghiệm thu sản xuất |

Tài liệu [Troubleshoot refresh scenarios của Microsoft](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-troubleshooting-refresh-scenarios) là điểm tra cứu mã lỗi/điều kiện refresh theo ngữ cảnh. Không mang một hướng dẫn khắc phục cho nguồn khác áp nguyên cho SAP; mã lỗi, sản phẩm và lớp đường chạy phải khớp trước.

## Bài thực hành

Các bài dưới đây dùng độc lập từ fixture gốc; không cộng dồn lỗi giữa các bài.

### Bài 1. Số còn hiển thị sau lỗi

Lúc 09:30, bảng có 6 khóa L01–L06, EUR 210 và USD 40. Lịch sử cho thấy lần thử 09:02 không xác thực được; người dùng vừa bấm Refresh một lần nữa nhưng chưa có kết quả xác nhận.

Hãy ghi snapshot quan sát được, tuổi nguồn, last accepted load, trạng thái nghiệm thu và ba dữ kiện cần gửi đầu mối vận hành. Không yêu cầu gửi credential.

### Bài 2. Phạm vi dịch vụ khác Desktop

Desktop dưới U_A có 8 dòng, EUR 290 và USD 40. Dịch vụ có 11 dòng, EUR 490 và USD 40; ba khóa thêm là L07/L08/L15. Cả hai kết thúc lúc 09:05.

Có thể gọi dịch vụ là “đã làm mới đầy đủ hơn” không? Viết kết luận, phần chênh lệch theo khóa và hành động tiếp theo. Có được dùng slicer A100 để thay bằng chứng quyền không?

### Bài 3. Làm mới lại hai lần

Harness nối `scope(S1,U_A)` với `scope(S2,U_A)` rồi thông báo đã lấy đủ 14 dòng. Tính số khóa phân biệt, tổng theo currency và giải thích tại sao chia tổng cho 2 cũng sai. Với hợp đồng snapshot đầy đủ, hai lần thử lại cùng S2 cần giữ đặc tính gì?

### Bài 4. Cùng tổng, khác chi tiết

Từ S2/U_A, biến thể A bỏ L04; biến thể B giữ đủ dòng nhưng đổi L01 thành 90 EUR và L05 thành 90 EUR, chỉ thay AMOUNT.

Nêu riêng phép kiểm nào bắt được từng biến thể. Nếu chỉ so tổng, số dòng và tập khóa, biến thể nào còn có thể lọt? Viết tên hai dòng cần giữ làm bằng chứng ở biến thể B.

### Bài 5. Hai bảng khác mốc

Chi tiết báo cáo hiện 7 dòng EUR/290, chỉ tiêu tổng hiện 210 EUR. Phần USD ở cả hai là 40. Mỗi đối tượng đều có nhãn “đã refresh” nhưng một nhãn lúc 08:05, một nhãn lúc 09:05.

Hãy đề xuất thứ tự kiểm, giải thích tại sao USD không phân biệt được hai snapshot và viết trạng thái bộ báo cáo trước khi xác minh. Có đủ căn cứ nói SAP tính tổng sai chưa?

### Bài 6. Đọc đúng giới hạn

Một người đề nghị đổi `CommandTimeout` vì không mở được kết nối trong 15 giây. Người khác muốn tăng số lượt đồng thời vì một ca đã quan sát quá 120 giây.

Chỉ ra lớp nào cần phân biệt, nguồn tài liệu cần đối chiếu, lý do không tự tăng cấu hình và điều chưa biết về trạng thái câu lệnh phía nguồn. Phân biệt ngưỡng 120 giây của case với mặc định connector.

### Bài 7. Đúng nội dung nhưng quá hạn độ mới

S2 đã được chấp nhận lúc 09:05. Tại 09:50 chưa có snapshot mới. Có đầy đủ 8 khóa U_A, EUR 290 và USD 40. Một nhãn trên báo cáo vừa đổi thành “cập nhật 09:50”.

Tính tuổi nguồn và tuổi lần tải. Kết luận theo ngưỡng 45 phút, nêu cách hiển thị có trách nhiệm và điểm nào phải xác minh trước khi đổ lỗi cho consumer.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và lập luận cho Bài 1–7</summary>

### Bài 1

Dữ liệu khớp S1/U_A. Tuổi nguồn tại 09:30 là `09:30 - 07:55 = 95 phút`; last accepted load vẫn 08:05. Lần bấm mới chưa có kết quả không đổi hai mốc này. Trạng thái là STALE; không được dùng như báo cáo hiện thời theo hợp đồng 45 phút.

Gửi mã lần chạy/giờ có timezone, đường chạy và loại lỗi đã che bí mật, cùng snapshot/mốc được chấp nhận cuối. Nếu cần nhận diện nguồn, dùng mã kết nối đã được phê duyệt trong phạm vi người nhận. Người quản trị xác nhận lớp xác thực; người thử không gửi mật khẩu hoặc tự thử tài khoản khác.

### Bài 2

Không. Dịch vụ có tập khóa của U_AB thay vì chuẩn U_A. Ba khóa B200 tạo chênh EUR `200 - 50 + 50 = 200`; `290 + 200 = 490`. Timestamp giống không sửa được lỗi phạm vi.

Dừng phân phối kết quả sai phạm vi, giữ bằng chứng tối thiểu theo quy trình và yêu cầu xác nhận identity/role/đường đọc. Slicer chỉ thay cách xem, không chứng minh bản dữ liệu hoặc quyền đã được bảo vệ đúng.

### Bài 3

14 dòng vật lý nhưng 8 khóa; 6 khóa cũ xuất hiện hai lần. EUR là 500, USD là 80. Chia 2 cho EUR được 250, vẫn sai 290 vì L13/L14 chỉ có một lần; đúng tình cờ với USD không chứng minh phương pháp đúng.

Với bản đầy đủ, đọc lại cùng S2 phải tạo cùng tập 8 khóa và cùng giá trị, không tăng số chứng từ chỉ vì retry. Bài chỉ xác nhận đặc tính hợp đồng này trên harness, không chỉ định thay cơ chế nạp thật.

### Bài 4

A thiếu khóa L04: so tập khóa hai chiều và số dòng phát hiện, tổng tiền không phát hiện. B đủ khóa/số dòng/tổng nhưng sai giá trị trên L01 và L05; chỉ so thuộc tính/số tiền theo khóa hoặc bằng chứng chi tiết tương đương mới bắt được.

Không gộp hai chênh -10/+10 thành 0 để đóng ngoại lệ. Nếu không có lớp chi tiết được phép, giới hạn kết luận là chưa kiểm chứng giá trị từng dòng.

### Bài 5

Ghi MIXED_OBJECT_VERSIONS theo mô tả ca, chưa kết luận nguồn sai. Chốt đúng đối tượng/công thức, snapshot và phạm vi refresh; so bộ lọc, identity và bảng nền của KPI với chi tiết. Sau đó refresh đúng phạm vi được phép rồi đối chiếu lại cả hai.

USD bằng 40 ở S1 và S2, nên không có sức phân biệt. EUR 210/290 và sự hiện diện L13/L14 mới giúp xác định khác mốc. Nhãn refresh phải gắn với từng đối tượng và dữ liệu thực; không lấy một nhãn chung thay tất cả.

### Bài 6

ConnectionTimeout liên quan mở kết nối, CommandTimeout liên quan truy vấn; ngân sách quan sát 120 giây là ngưỡng nội bộ bài tập, không cùng đơn vị ý nghĩa với mọi timeout khác. Đối chiếu tài liệu SapHana.Database, connector/host và cấu hình vận hành đã được xác nhận.

Chưa rõ nguyên nhân chậm, hàng đợi, trạng thái job hay câu lệnh nguồn. Tăng số lượt hoặc timeout có thể tăng tải mà không sửa vấn đề. Dừng ca theo kế hoạch, ghi chưa có bản mới được chấp nhận và nhờ người vận hành được phép xác nhận trạng thái; không suy “hết chờ” là “nguồn đã hủy”.

### Bài 7

Tuổi nguồn là `09:50 - 08:55 = 55 phút`. Tuổi lần tải là `09:50 - 09:05 = 45 phút`. Hai tuổi khác nhau; điều kiện bài dùng tuổi nguồn nên không đạt 45 phút.

Giữ nhãn S2/as-of 08:55 và trạng thái cũ, không gắn 09:50 làm mốc dữ liệu. Xác minh nguồn có snapshot mới sẵn sàng chưa, consumer có chạy đúng đường không và lịch/lần thử gần nhất ra sao. Không đủ căn cứ quy consumer hỏng chỉ từ nguồn chưa có mốc mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một tỷ lệ 40% không đổi chưa chứng minh refresh thất bại hoặc thành công?
2. Khi nào “lần nạp mới nhất” và “bản dữ liệu mới nhất được chấp nhận” là hai sự kiện khác nhau?
3. Một người đăng nhập lại Excel có chứng minh kết nối dịch vụ đã tái xác thực không?
4. Tại sao ca dòng bằng 0 phải có trong bộ thử làm mới?
5. Vì sao hai visual DirectQuery cùng trang vẫn cần xét tính nhất quán thời điểm?
6. Nếu không biết SOURCE_AS_OF, có nên lấy giờ mở workbook để tính độ mới không?
7. Sau khi sửa lỗi xác thực, phần nghiệm thu nào vẫn phải thực hiện lại?

<details>
<summary>Mở gợi ý trả lời câu hỏi 1–7</summary>

1. S1 và S2 của A100/EUR có cùng margin 40% dù amount và tập khóa khác. Tỷ lệ chỉ là một phép kiểm, không định danh snapshot.
2. Lần thử có thể lỗi hoặc hoàn tất kỹ thuật nhưng sai quyền/khóa/độ mới. Chỉ bản qua các cửa chấp nhận mới làm đổi last accepted.
3. Không. Phiên ứng dụng, credential nguồn Desktop và kết nối gateway là các lớp cần xác minh riêng theo đúng đường chạy.
4. Mất L04 không làm tổng đổi. Nó kiểm chứng liệu phép kiểm đang thực sự bao phủ khóa hay chỉ nhìn tiền.
5. Truy vấn, cache và thời điểm thực thi của đối tượng có thể khác; cùng mode không chứng minh cùng snapshot. Cần thiết kế và bằng chứng chốt mốc nếu nghiệp vụ yêu cầu.
6. Không. Ghi chưa xác định độ mới, xin mốc nguồn có thẩm quyền hoặc giữ giới hạn kết luận; không bịa một mốc thay thế.
7. Đúng identity/phạm vi, đủ khóa, giá trị từng khóa, tiền tệ, chỉ tiêu, đối tượng liên quan, snapshot và tuổi nguồn. “Đăng nhập được” không tự hoàn thành các kiểm đó.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ ghi đúng sản phẩm, connector, mode, đối tượng và phiên bản của đường đọc đang xét.
- [ ] Kết quả Desktop, dịch vụ/gateway và add-in có trạng thái riêng; đường chưa thử không bị đánh dấu đạt.
- [ ] Người xem, danh tính nguồn hiệu lực và chủ vận hành đã được xác nhận trong phạm vi được phép; phiếu không chứa bí mật.
- [ ] SOURCE_AS_OF thuộc đúng snapshot hiển thị; không dùng ngày chứng từ, giờ mở tệp hoặc giờ bấm Refresh thay mốc nguồn.
- [ ] Thời gian thử, last accepted load và thời điểm quan sát tách biệt, cùng timezone; RF02 tại 09:30 có tuổi nguồn 35 và tuổi tải 25 phút.
- [ ] S2/U_A có đúng L01–L06/L13/L14, tám khóa duy nhất/bảy chứng từ; không có B200 hoặc C300.
- [ ] Giá trị từng khóa khớp và nhóm EUR/USD lần lượt là 290/174/116 và 40/20/20; giữ dấu âm, dòng 0 và tỷ lệ từ thành phần.
- [ ] Các ca stale, mixed-object, thiếu kết quả, mất L04, bù trừ và retry lặp khóa bị phát hiện; không chỉ so một tổng.
- [ ] Mỗi giới hạn có lớp, đơn vị và nguồn tài liệu/cấu hình; ngưỡng nội bộ 120 giây không bị gọi là timeout nhà cung cấp.
- [ ] Lịch, gateway, nguồn và xác thực có người phụ trách cùng bằng chứng tối thiểu; chưa rõ job còn chạy thì chưa thử chồng.
- [ ] Oracle tính toán, quan sát giả lập và runtime được ghi tách; ca connector chưa chạy vẫn ở trạng thái chưa xác minh.
- [ ] Lỗi cũ, ngoại lệ, điều kiện thử lại và giới hạn kết luận được giữ; không cấp quyền, đổi tài khoản hay cấu hình để ép PASS.

## 10. Tổng kết

Kiểm tra làm mới là kiểm tra **phiên bản dữ liệu có thể tin được**, không chỉ kiểm tra nút bấm hoặc một nhãn thành công. Mốc nguồn, identity, đường chạy, tập khóa và ngưỡng độ mới phải giải thích được cùng một bản đang hiển thị.

Trong RF-08, báo cáo A100 đạt trên fixture S2 khi có đúng 8 khóa/7 chứng từ, EUR 290 và USD 40, không thay phạm vi U_A và có tuổi nguồn phù hợp tại thời điểm kiểm. Lần thử lỗi, bản cũ còn trên màn hình hoặc một tổng không đổi đều được ghi đúng nghĩa thay vì bị che bằng timestamp mới.

Các phép tính và quyết định ở bài này là nền tảng để thiết kế kiểm thử sandbox được phép. Chúng không xác nhận một hệ thống SAP, workbook, gateway hoặc Power BI thật đã được triển khai hay nghiệm thu.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được tra cứu cho các hành vi sản phẩm đã dẫn trong bài. Fixture, lịch sử giả lập, ngưỡng 45 phút/120 giây, mã trạng thái nghiệm thu và bảng RF-08 là thiết kế học tập, không phải cấu hình hoặc cam kết từ SAP/Microsoft. Khi áp dụng, tra lại đúng phiên bản và điều kiện hỗ trợ của hệ thống.

1. [SAP Learning — Refreshing Your Table](https://learning.sap.com/courses/creating-workbooks-using-the-sap-analytics-cloud-add-in-for-microsoft-excel/refreshing-your-table_a1c5344d-6674-4392-a56e-80381e54135d): phạm vi refresh và dấu thời gian bảng trong SAP Analytics Cloud, add-in for Microsoft Excel.
2. [SAP Learning — Opening a Workbook](https://learning.sap.com/courses/creating-workbooks-using-the-sap-analytics-cloud-add-in-for-microsoft-excel/opening-a-workbook_b9b36617-8d88-4375-8355-c3575c085415): workbook đã lưu, đăng nhập lại và refresh dữ liệu.
3. [Microsoft Learn — Data refresh in Power BI](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-data): các lớp làm mới, storage mode và thông tin lịch sử.
4. [Microsoft Learn — Configure scheduled refresh](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-scheduled-refresh): lịch, trạng thái gateway/credential, lịch sử và điều kiện lịch bị dừng.
5. [Microsoft Learn — Manage your data source: SAP HANA](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-enterprise-manage-sap): ánh xạ nguồn HANA qua gateway cho ngữ cảnh Power BI.
6. [Microsoft Learn — Overview of single sign-on for on-premises data gateways](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-sso-overview): phân biệt identity theo nguồn, SSO và loại đường chạy.
7. [Microsoft Learn — SapHana.Database](https://learn.microsoft.com/en-us/powerquery-m/saphana-database): ý nghĩa ConnectionTimeout/CommandTimeout và các giá trị mặc định được tra cứu.
8. [Microsoft Learn — SAP HANA database connector](https://learn.microsoft.com/en-us/power-query/connectors/sap-hana/overview): driver, host và phạm vi khả năng connector.
9. [Microsoft Learn — SAP BW implementation details](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/implementation-details): ExecutionMode, BatchSize và đánh đổi khi lấy dữ liệu BW.
10. [Microsoft Learn — DirectQuery in Power BI](https://learn.microsoft.com/en-us/power-bi/connect-data/desktop-directquery-about): cache, thời điểm visual và giới hạn theo môi trường DirectQuery.
11. [Microsoft Learn — Troubleshoot refresh scenarios](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-troubleshooting-refresh-scenarios): tra cứu sự cố refresh theo đúng sản phẩm và lớp vận hành.
