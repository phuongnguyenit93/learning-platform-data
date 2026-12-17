# Ngăn lộ dữ liệu qua tệp xuất và bộ nhớ đệm báo cáo

> **Trọng tâm bài học:** Kiểm chứng đúng tập dòng, cột và mức chi tiết đi vào bản giao cho từng audience, không chỉ số đang hiện trên báo cáo. **Nguyên tắc cốt lõi:** Quyền truy vấn, dữ liệu đã lưu và quyền mở/phân phối hiện vật cần bằng chứng riêng; tổng khớp, đăng xuất hay thu hồi tại nguồn không tự chứng minh bản giao đã sạch hoặc mọi bản sao đã bị thu hồi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt quyền truy vấn tại SAP, quyền mở bản đã lưu và quyền phân phối cho từng audience.
2. Lập hợp đồng cùng manifest cho bản chi tiết, bản tổng hợp và mẫu không kèm số liệu trước refresh.
3. Tính và kiểm schema, tập khóa hai chiều, số chứng từ, số tiền từng dòng và tổng có dấu của fixture.
4. Thiết kế ca phát hiện thiếu dòng 0, thừa dữ liệu ngoài phạm vi, cột cấm và sai lệch bù trừ dù net khớp.
5. Chọn bằng chứng kiểm hiện vật theo đúng sản phẩm, loại add-in, vai trò người xem và đường xuất được duyệt.
6. Lập kết luận có giới hạn cho refresh, thu hồi và lưu giữ bằng chứng, không mở rộng quyền hoặc truy xuất nội dung ngoài phạm vi.

Một báo cáo SAP có thể hiển thị đúng phạm vi cho từng người nhưng bản Excel được gửi đi lại không còn chịu cùng cơ chế kiểm soát. Điểm cần chứng minh không chỉ là “người xem đã đăng nhập”, mà là **đúng dữ liệu đã đi vào đúng bản giao, đúng người được nhận và phần dữ liệu đã lưu được xử lý thế nào khi quyền thay đổi**.

Bài này thuộc chương **Excel và BI ngoài SAP** của `SAP_DATA_ANALYTICS`. Ta theo một tập chứng từ tổng hợp từ nguồn phân tích SAP, qua công cụ tiêu thụ, tới tệp hoặc bản dữ liệu lưu sẵn. Mục tiêu là thiết kế và kiểm chứng bản giao tối thiểu, không phải học cách mở dữ liệu ẩn, trích cache hay vượt kiểm soát truy cập.

Toàn bộ tài khoản, công ty, chứng từ, chính sách và quan sát bên dưới là giả lập. Các phép tính được suy ra từ fixture công bố trong bài; **không phải kết quả đã chạy trên SAP, Power BI hoặc Excel thật**. Khi kiểm thử triển khai, chỉ dùng sandbox, tài khoản và đối tượng được chủ dữ liệu cho phép. Không đưa dữ liệu sản xuất vào bài tập, không đổi quyền, không xuất tệp thật hoặc gửi cho bên thứ ba từ các ví dụ này.

## 1. Phân biệt ba câu hỏi thường bị gộp thành một

### 1.1. Quyền truy vấn, quyền mở bản lưu và quyền phân phối

Ba câu hỏi có thể có ba câu trả lời khác nhau:

1. **Ai được truy vấn?** Danh tính có hiệu lực tại SAP hoặc lớp dữ liệu nào, được đọc công ty, kỳ và thuộc tính nào?
2. **Ai được mở bản đã lưu?** Một workbook, tệp CSV, ảnh hoặc bản dữ liệu nhập đã nằm trong một nơi lưu khác. Nơi đó đang kiểm soát ai được mở nó?
3. **Ai được phân phối tiếp?** Người được xem một báo cáo nội bộ có được tải dữ liệu, gửi chi tiết chứng từ hoặc tạo một bản tổng hợp mới cho nhóm khác không?

Ví dụ, U_AB được đối chiếu A100 và B200 trên nguồn không có nghĩa U_AB được gửi một workbook chứa cả hai công ty cho nhóm A100. Cũng không thể suy rằng việc U_A không còn truy vấn được vào ngày mai đã làm biến mất các giá trị U_A được phép xuất hôm nay.

Trong bài, **bản giao** là đúng hiện vật người nhận sẽ có: một tệp cụ thể, một phiên bản trong kho tài liệu hoặc một sản phẩm dữ liệu có audience xác định. Không dùng ảnh chụp màn hình của người làm báo cáo thay cho kiểm tra bản giao cuối.

### 1.2. Dữ liệu đang hiển thị không phải toàn bộ nội dung được phân phối

Một trang tổng hợp có thể được dựng từ nhiều thành phần: bảng phân tích, vùng ghi chú, kết quả dán giá trị, nguồn nhập hoặc các đối tượng hỗ trợ. Người chuẩn bị bản giao cần biết thành phần nào đã được đưa vào thiết kế của chính mình. Không được kết luận an toàn chỉ vì trang đang mở không có tên khách hàng.

Đây là nguyên tắc thiết kế, không phải lời mời tìm cách mở phần không được cấp quyền. Trong bài tập, ta biết trước toàn bộ fixture và manifest thành phần vì chính ta tạo chúng. Nếu kiểm tra một tài liệu thật mà không có quyền với nội dung bên trong, dừng ở việc yêu cầu tác giả hoặc chủ dữ liệu cung cấp bản tối thiểu và bằng chứng kiểm tra phù hợp.

### 1.3. Tính đúng và tính kín là hai cửa nghiệm thu riêng

Bản giao vừa phải **đủ và đúng số liệu**, vừa phải **không chứa dữ liệu ngoài hợp đồng**. Bản có tổng đúng vẫn có thể thừa dòng ngoài phạm vi; bản không có dòng cấm vẫn có thể thiếu giao dịch số tiền bằng không.

| Cửa nghiệm thu | Câu hỏi kiểm chứng | Không được thay bằng |
|---|---|---|
| Đúng dữ liệu | Đúng tập khóa, tần suất, giá trị, kỳ, tiền tệ và snapshot? | Một ô grand total bằng nhau |
| Đúng phạm vi | Chỉ những dòng, cột, mức chi tiết được audience nhận? | Slicer đang chọn A100 |
| Đúng bản giao | Bản được kiểm có chính là bản chuẩn bị chia sẻ? | Kiểm bản nháp rồi gửi bản khác |
| Đúng vòng đời | Có chủ sở hữu, nơi lưu, hạn dùng và cách xử lý bản cũ? | Ghi chữ “nội bộ” vào tên tệp |
| Đúng bằng chứng | Đã tách kỳ vọng, quan sát và phần chưa kiểm? | Nhãn PASS không kèm điều kiện |

## 2. Lập bản đồ nơi dữ liệu có thể được lưu

### 2.1. Theo dòng dữ liệu thay vì theo tên công cụ

Với một báo cáo dùng dữ liệu từ CDS, Datasphere, BW/4HANA hoặc calculation view HANA, hãy vẽ đường thực tế đang bàn giao. Không mặc định quyền ở tầng đầu tự truyền qua mọi chặng.

```mermaid
flowchart TD
    S["Nguồn SAP và phạm vi quyền đã được duyệt"] --> Q["Truy vấn với danh tính có hiệu lực"]
    Q --> C["Công cụ phân tích và đường tiêu thụ"]
    C --> L["Bản lưu hoặc dữ liệu đã nhập"]
    C --> T["Mẫu workbook không kèm số liệu"]
    L --> X["Bản xuất tối thiểu cho một audience"]
    T --> R["Người nhận làm mới bằng quyền riêng"]
    X --> V["Kiểm dòng, cột, tổng và nội dung bản giao"]
    R --> V
    V --> G{"Đủ bằng chứng cho hợp đồng?"}
    G -->|Có| H["Phê duyệt đúng phiên bản và nơi lưu"]
    G -->|Chưa| B["Giữ bản chưa đạt, không phân phối"]
    H --> E["Theo dõi hạn dùng, đổi quyền và bản thay thế"]
```

“Bản lưu” trong sơ đồ là một nhóm hiện vật phải định danh, không phải tuyên bố mọi sản phẩm có cùng loại cache. Không suy rằng xóa một loại cache ứng dụng sẽ xóa workbook, dữ liệu nhập, tệp xuất hoặc phiên bản cũ ở nơi khác.

### 2.2. Phân loại bản lưu bằng câu hỏi kiểm thử

| Loại hiện vật trong thiết kế | Điều cần ghi nhận | Bằng chứng cần có trước khi giao |
|---|---|---|
| Workbook phân tích còn khả năng làm mới | Nguồn, add-in/connector, trạng thái dữ liệu đã lưu, danh tính khi refresh | Kết quả mở ban đầu và kết quả refresh được kiểm riêng |
| Bản xuất giá trị cố định | Grain, tập khóa hoặc khóa nhóm, danh sách cột, snapshot | Đối chiếu đúng nội dung bản xuất với hợp đồng audience |
| Bản dữ liệu nhập vào lớp BI | Phạm vi dữ liệu đã nhập, chính sách đọc tại lớp BI, người refresh | Kiểm quyền lớp BI riêng với quyền tại nguồn SAP |
| Tài liệu tổng hợp, PDF hoặc ảnh | Con số, nhãn, chú thích và mức chi tiết được công bố | Người duyệt xác nhận toàn bộ nội dung nằm trong phạm vi |
| Mẫu dùng lại | Bố cục và kết nối được phép, không kèm số liệu nghiệp vụ trước refresh | Mở mẫu sạch và thử với người dùng mô phỏng đúng phạm vi |
| Bản đã chia sẻ trong kho quản lý | Audience, phiên bản, liên kết, thời điểm hết nhu cầu | Quy trình thay thế/thu hồi và xác nhận của bên quản lý kho |

Mỗi hàng là một đối tượng quản trị khác nhau. Nếu luồng dự kiến chỉ có mẫu T-EMPTY nhưng thực tế lại gửi tệp D-A có dữ liệu, đó là thay đổi loại bản giao, cần nghiệm thu lại; không phải chỉ đổi tên tệp.

### 2.3. Ba ranh giới không được bỏ qua

- **Từ SAP sang lớp BI:** Một tài khoản kỹ thuật được phép nạp nhiều công ty không tự chứng minh từng người dùng BI chỉ thấy phần được duyệt. Cần chính sách và kiểm thử ở lớp đang phục vụ họ.
- **Từ phiên phân tích sang tệp:** Dữ liệu được phép hiển thị trong phiên của tác giả chưa chắc được phép lưu vào hiện vật gửi cho người khác.
- **Từ kho quản lý sang bản sao:** Khả năng thu hồi một liên kết không phải bằng chứng rằng tất cả bản sao đã tải về đều bị thu hồi.

Với mỗi ranh giới, ghi cả bên chịu trách nhiệm và điều chưa thể xác minh. “Không biết dữ liệu có lưu hay không” là một khoảng trống cần giải quyết trước bàn giao, không phải lý do mặc định nó không lưu.

## 3. Dùng đúng kiểm soát của từng sản phẩm

Phần này ghi các điểm sản phẩm được tài liệu chính thức mô tả. Chúng là căn cứ để lập kế hoạch thử, không phải xác nhận tenant đang có đúng cấu hình. Chọn tài liệu khớp sản phẩm, phiên bản, loại kết nối và chế độ sử dụng.

### 3.1. SAP Analytics Cloud, add-in for Microsoft Excel

Tài liệu **Analyzing Data**, bản ngày 26/11/2026 được tra cứu, nêu rằng đăng xuất vẫn để bảng trong sheet. Tài liệu cũng mô tả **Refresh → Clear Data** để dọn dữ liệu trước chia sẻ; sau đó người nhận dùng **Refresh All** và chỉ thấy dữ liệu được cấp quyền. Hai thao tác không tương đương. [SAP: Analyzing Data, mục Sign Out và Save and open workbooks](https://help.sap.com/doc/e2ff95c954254f8db615df109ecaecdf/cloud/en-US/analyzing_data_cloud_en.pdf).

Khi áp dụng, chủ workbook cần kiểm cả các vùng do họ tự tạo ngoài bảng add-in. Không suy rộng thao tác của add-in thành chứng nhận cho mọi giá trị dán tay, chú thích hoặc bản sao trong kho. Bài tập bên dưới đặt chúng vào manifest để tránh bỏ sót ngay từ thiết kế.

### 3.2. Không nhầm hai họ SAP add-in

**SAP Analysis for Microsoft Office, edition for SAP Analytics Cloud** có thuộc tính workbook **Remove Data Before Saving** được mô tả cho dữ liệu phân tích lấy bằng chức năng Analysis. Không dùng tên thuộc tính này như một hướng dẫn chung cho mọi SAP Excel add-in. [SAP: What is SAP Analysis for Microsoft Office, edition for SAP Analytics Cloud](https://help.sap.com/docs/SAP_ANALYSIS_OFFICE_CLOUD/b25c777a2c8c4e3da2f472cce24f289c?locale=en-US&state=PRODUCTION&version=2.8.28.0).

Hồ sơ thử phải ghi tên sản phẩm đầy đủ, phiên bản và chức năng thực sự dùng. Nếu không khớp, giữ “chưa xác minh”, không hướng dẫn người dùng đổi cấu hình theo một sản phẩm khác.

### 3.3. Kiểm soát xuất tại mô hình SAC không phải một nút chặn mọi bản sao

Tài liệu SAC mô tả **Allow Export and API Access** trong Access and Privacy cho khả năng xuất mô hình liên quan. Với live model, tên tùy chọn và phạm vi khác; tài liệu có lưu ý về **Restrict Export to CSV** với cơ chế legacy. Phải đối chiếu đúng loại mô hình và đường xuất, không gọi một tùy chọn là “cấm tất cả xuất”. [SAP: Export Models and Data](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/986358761788405e938e68204723676c.html).

Trong bài, người kiểm thử không tự thay các công tắc này. Quản trị viên xác nhận cấu hình đã được phê duyệt và cung cấp bằng chứng đúng đường cần kiểm; kiểm thử chỉ ghi kết quả tương ứng với hợp đồng.

### 3.4. Power BI: tách quyền dữ liệu khỏi quyền xuất

Microsoft phân biệt các lựa chọn dữ liệu tổng hợp/chi tiết khi xuất và các hạn chế theo báo cáo, quản trị viên, quyền dữ liệu. Tài liệu cũng nêu xuất chịu RLS khi RLS được áp dụng. Không đánh đồng một visual với mọi lựa chọn xuất của nó. [Microsoft: Export data from a Power BI visualization](https://learn.microsoft.com/en-us/power-bi/visuals/power-bi-visualization-export-data).

Các thiết lập tenant có phạm vi riêng cho đường xuất/chia sẻ. Chốt danh sách đường cần cho phép hoặc chặn với quản trị viên thay vì thử một định dạng rồi kết luận mọi định dạng giống nhau. [Microsoft: Export and sharing settings](https://learn.microsoft.com/en-us/fabric/admin/service-admin-portal-export-sharing).

Để kiểm RLS trong workspace, phải dùng đúng vai trò mục tiêu. Microsoft lưu ý RLS không áp cho các vai trò workspace Admin, Member hoặc Contributor như với Viewer. Một lần thử dưới vai trò biên tập không thay cho phép thử người xem. [Microsoft: Row-level security with Power BI](https://learn.microsoft.com/en-us/fabric/security/service-admin-row-level-security).

### 3.5. Nhãn độ nhạy không thay phân quyền và không đi theo mọi định dạng

Theo Microsoft, nhãn trong Power BI service không thay quyền truy cập nội dung ở service. Khi dữ liệu đi theo đường xuất được hỗ trợ, bảo vệ tệp phụ thuộc cấu hình nhãn; CSV không nằm trong các đường được áp nhãn/bảo vệ đó. Vì vậy phải kiểm đúng hiện vật và đường xuất, không chỉ nhìn nhãn trên báo cáo. [Microsoft: Sensitivity labels in Power BI](https://learn.microsoft.com/en-us/fabric/enterprise/powerbi/service-security-sensitivity-label-overview).

Bài tập không yêu cầu tạo hoặc gỡ nhãn. Hợp đồng chỉ yêu cầu bên quản trị cung cấp bằng chứng bảo vệ thích hợp; nếu chưa có, không chuyển sang định dạng yếu hơn để “gửi cho kịp”.

### 3.6. Workbook có kết nối vẫn cần được quản lý như một hiện vật

Microsoft mô tả **Analyze in Excel** và **Export to Excel with live connection** là những đường tạo workbook có khả năng refresh; chúng có điều kiện quyền và tenant riêng. Khả năng refresh không có nghĩa workbook là một liên kết rỗng không chứa giá trị đã hiển thị. [Microsoft: Create Excel workbooks with refreshable Power BI data](https://learn.microsoft.com/en-us/power-bi/collaborate-share/office-integration/service-analyze-in-excel).

Microsoft cũng phân biệt bảo vệ sheet với bảo vệ quyền mở tệp: bảo vệ worksheet không phải tính năng bảo mật dữ liệu. Do đó, khóa ô hoặc làm một sheet chỉ đọc không phải bằng chứng đã loại dữ liệu khỏi bản giao. [Microsoft: Protection and security in Excel](https://support.microsoft.com/en-us/excel/protection-and-security-in-excel).

## 4. Chốt hợp đồng bản giao trước khi tạo tệp

### 4.1. Hợp đồng gồm dòng, cột, audience và vòng đời

Một hợp đồng khả dụng cần trả lời tối thiểu:

| Thuộc tính | Ví dụ trong tình huống học tập | Sai lầm cần tránh |
|---|---|---|
| Mục đích | Đối chiếu chứng từ A100 kỳ 011 | Dùng lại một file liên công ty cho mọi cuộc họp |
| Audience | Nhóm A-TEAM đã được duyệt, không bao gồm nhà cung cấp | “Ai có đường dẫn đều được” |
| Grain | Một dòng chứng từ giả lập theo ROW_KEY | Chỉ nêu tổng tiền mà không nêu mức chi tiết |
| Phạm vi | Năm tài chính 2026, kỳ 011, POSTED, VND, A100 | Lọc tại UI nhưng tải dữ liệu rộng hơn vào bản giao |
| Cột được phép | Danh sách cho phép tường minh ở mục 5.3 | Xuất mọi cột rồi ẩn cột không dùng |
| Snapshot | S1, chốt cho lượt đối chiếu | Đổi số nguồn trong khi đang so bản xuất |
| Kiểu hiện vật | D-A: bản chi tiết tĩnh; hoặc T-EMPTY: mẫu không số liệu | Gọi chung tất cả là Excel |
| Nơi lưu và chia sẻ | Kho quản lý được chỉ định trong tình huống | Gửi qua kênh cá nhân không nằm trong phê duyệt |
| Hạn dùng | Tối đa 7 ngày theo quy ước học tập | Cho rằng nhãn “hết hạn” tự làm tệp không mở được |
| Điều kiện dừng | Có khóa/cột ngoài phạm vi, bảo vệ chưa xác minh hoặc phiên bản sai | Sửa nhãn PASS mà không sửa hiện vật |

Bảy ngày là giả định của bài, không phải yêu cầu pháp lý hay mặc định của sản phẩm. Nếu tổ chức có chính sách lưu trữ hoặc yêu cầu bảo toàn bằng chứng, chủ dữ liệu và bộ phận quản trị xác nhận cách áp dụng trước khi xóa hoặc thay bản.

### 4.2. Quyền người tạo không quyết định quyền người nhận

Ta dùng ba nhóm giả lập:

- **A-TEAM:** chỉ được nhận chi tiết A100 của lát dữ liệu đã chốt. Thành viên thử U_A có cùng phạm vi truy vấn mục tiêu.
- **CONSOL-TEAM:** được nhận chi tiết A100/B200 nếu tác vụ đối chiếu liên công ty được phê duyệt. U_AB dùng để kiểm phạm vi rộng này, không phải tài khoản dùng thay U_A.
- **MGMT-AB:** chỉ được nhận số tổng hợp theo công ty, không nhận khóa chứng từ hoặc thuộc tính khách hàng. Việc được nhận tổng của hai công ty không cấp quyền nhận chi tiết.

Người ngoài các nhóm này, bao gồm người dùng mô phỏng V_EXT, không nằm trong audience của bất kỳ bản giao nào trong bài. Không gửi thử cho một người thật để xem họ có mở được không; dùng danh tính thử được chuẩn bị và phê duyệt trong sandbox.

### 4.3. Mặc định tạo mới từ phần dữ liệu tối thiểu

Nếu thiết kế cho phép, tạo hiện vật mới từ tập đã giới hạn dòng và cột trước khi nạp vào bản giao. Cách này làm giảm nhu cầu “dọn một workbook rộng quyền rồi hy vọng đã sạch”. Nó vẫn cần kiểm số và kiểm nội dung; không phải một phép chứng minh tự động.

Một workbook làm việc chứa chi tiết liên công ty có thể tiếp tục được giữ trong phạm vi CONSOL-TEAM. Bản giao D-A phải là một hiện vật khác với hợp đồng riêng, không phải cùng workbook được đổi slicer về A100 rồi chuyển cho A-TEAM.

## 5. Fixture tổng hợp và các đầu ra được phép

### 5.1. Dữ liệu gốc S1

Các mã trong bảng chỉ là định danh học tập, không phải tên bảng/cột chuẩn của SAP. `ROW_KEY` duy nhất trong fixture. Một hệ thống thật phải xác nhận khóa nghiệp vụ đầy đủ theo hệ nguồn, client, loại chứng từ, năm và dòng; không suy từ định danh đơn giản này.

Mọi dòng dưới đây thuộc năm tài chính 2026 và snapshot S1. Cột `CUSTOMER_ALIAS` và `INTERNAL_NOTE` nằm ở nguồn học tập để minh họa tối thiểu hóa; **không được đưa vào bản giao nào của bài**, kể cả khi để trống.

| ROW_KEY | COMPANY | PERIOD | DOCUMENT | ITEM | STATE | CURRENCY | AMOUNT | CUSTOMER_ALIAS | INTERNAL_NOTE |
|---|---|---|---|---|---|---|---:|---|---|
| L01 | A100 | 011 | D101 | 10 | POSTED | VND | 1200000 | SYN-C01 | N01 |
| L02 | A100 | 011 | D101 | 20 | POSTED | VND | 300000 | SYN-C02 | N02 |
| L03 | A100 | 011 | D102 | 10 | POSTED | VND | -200000 | SYN-C03 | N03 |
| L04 | A100 | 011 | D103 | 10 | POSTED | VND | 0 | SYN-C04 | N04 |
| L05 | A100 | 011 | D104 | 10 | POSTED | VND | 700000 | SYN-C05 | N05 |
| L06 | B200 | 011 | D201 | 10 | POSTED | VND | 900000 | SYN-C06 | N06 |
| L07 | B200 | 011 | D202 | 10 | POSTED | VND | -100000 | SYN-C07 | N07 |
| L08 | B200 | 011 | D203 | 10 | POSTED | VND | 400000 | SYN-C08 | N08 |
| L09 | A100 | 011 | D105 | 10 | POSTED | USD | 25 | SYN-C09 | N09 |
| L10 | A100 | 010 | D106 | 10 | POSTED | VND | 800000 | SYN-C10 | N10 |
| L11 | C300 | 011 | D301 | 10 | POSTED | VND | 500000 | SYN-C11 | N11 |
| L12 | A100 | 011 | D107 | 10 | DRAFT | VND | 600000 | SYN-C12 | N12 |

Hợp đồng lát báo cáo là năm 2026, kỳ `011`, `POSTED`, `VND`, S1 và công ty thuộc phạm vi được duyệt. L09 không được cộng vào tổng VND; L10 khác kỳ; L11 ngoài hai phạm vi mục tiêu; L12 chưa POSTED. Không dùng việc các dòng đó không xuất hiện để suy ra một cơ chế quyền thực tế đã được cấu hình.

### 5.2. Bộ số kiểm soát độc lập

| Phạm vi | Khóa kỳ vọng | Dòng | Chứng từ phân biệt trong công ty | Tổng dương VND | Tổng âm VND | Tổng có dấu VND | Tổng trị tuyệt đối VND |
|---|---|---:|---:|---:|---:|---:|---:|
| A100 | L01–L05 | 5 | 4 | 2200000 | -200000 | 2000000 | 2400000 |
| B200 | L06–L08 | 3 | 3 | 1300000 | -100000 | 1200000 | 1400000 |
| A100/B200 | L01–L08 | 8 | 7 | 3500000 | -300000 | 3200000 | 3800000 |

Phép đếm chứng từ của cả phạm vi dùng khóa `(COMPANY, DOCUMENT)` trong fixture, không chỉ DOCUMENT. Trong A100, L01 và L02 cùng D101 nhưng là hai dòng khác nhau nên giữ cả hai khi xuất chi tiết. L04 có tiền 0 vẫn là một dòng cần đối chiếu.

### 5.3. Ba sản phẩm khác nhau từ cùng fixture

**D-A: bản chi tiết cho A-TEAM.** Có đúng L01–L05. Danh sách cột cho phép chính xác: `ROW_KEY`, `COMPANY`, `YEAR`, `PERIOD`, `DOCUMENT`, `ITEM`, `CURRENCY`, `AMOUNT`, `SNAPSHOT`. Không có STATE trong bản giao vì điều kiện POSTED đã được chốt ở hợp đồng và mô tả đi kèm; nếu nghiệp vụ cần STATE, đó phải là một thay đổi hợp đồng được duyệt, không tự thêm.

**S-AB: bản tổng hợp cho MGMT-AB.** Có đúng hai dòng sau. Các khóa chứng từ, dòng chứng từ, alias và ghi chú không được có trong hiện vật này.

| COMPANY | YEAR | PERIOD | CURRENCY | NET_AMOUNT | DOCUMENT_COUNT | SNAPSHOT |
|---|---:|---|---|---:|---:|---|
| A100 | 2026 | 011 | VND | 2000000 | 4 | S1 |
| B200 | 2026 | 011 | VND | 1200000 | 3 | S1 |

**T-EMPTY: mẫu cho người phân tích được phép.** Có bố cục, hướng dẫn và cấu hình kết nối đã được kiểm, nhưng không có dòng hoặc ô số liệu nghiệp vụ đã lưu để đọc trước refresh. Kết quả sau refresh phụ thuộc phạm vi người nhận đã được cấp: U_A đối chiếu A100, U_AB đối chiếu A100/B200. Đây là điều kiện chấp nhận phải thử, không phải kết luận chỉ từ tên mẫu.

`T-EMPTY` không phải `S-AB` bị xóa tổng trên màn hình; `S-AB` cũng không phải `D-A` bị giấu cột khóa. Đó là ba hợp đồng hiện vật khác nhau.

## 6. Sản phẩm mẫu: tạo và kiểm bản giao D-A đầu-cuối

### 6.1. Từ yêu cầu đến quyết định thiết kế

Yêu cầu giả lập: A-TEAM cần đối chiếu chứng từ đã ghi nhận kỳ 011, VND tại A100 trong bảy ngày. Họ không cần alias khách hàng, ghi chú hoặc công ty khác. Chủ dữ liệu chấp thuận bản chi tiết tĩnh D-A trong kho quản lý, không chấp thuận gửi bản chi tiết qua email cá nhân hoặc cho bên ngoài.

Bốn quyết định thiết kế:

1. **Giới hạn trước khi tạo bản giao.** D-A được dựng mới từ năm khóa A100 và chín cột cho phép, không xuất phạm vi A100/B200 rồi ẩn B200. Lý do: chứng minh phần không được nhận không có trong đầu vào xây hiện vật dễ hơn suy từ giao diện.
2. **Giữ khóa và snapshot.** Người đối chiếu cần lần ngược từ tổng 2.000.000 đến đúng L01–L05 tại S1. Xóa mọi khóa để “ẩn danh” có thể làm hỏng mục đích đối chiếu; tối thiểu hóa phải theo hợp đồng, không xóa tùy ý.
3. **Tách bảo vệ nơi lưu khỏi số liệu.** Bản đúng số vẫn không được đưa tới audience sai. Bằng chứng nội dung và bằng chứng truy cập là hai mục riêng trong hồ sơ.
4. **Tách bản làm việc khỏi bản phân phối.** Tác giả có thể làm việc trong phạm vi rộng hơn, nhưng phiên bản được kiểm và giao cho A-TEAM là D-A riêng. Mọi sửa sau kiểm đều làm mất hiệu lực phê duyệt nội dung trước đó.

### 6.2. Một manifest ngắn nhưng có tác dụng

Manifest là bảng kê hiện vật và điều kiện chấp nhận, không chứa mật khẩu hoặc thông tin truy cập nhạy cảm. Mẫu đã điền cho bài:

```text
ARTIFACT_ID: D-A-S1-001
PURPOSE: Đối chiếu A100 kỳ 011 năm 2026, VND, POSTED
AUDIENCE: A-TEAM theo danh sách đã duyệt trong sandbox
TYPE: Bản chi tiết tĩnh, không có đường refresh trong thiết kế học tập
SOURCE_SCOPE: S1; A100; 2026; 011; POSTED; VND
DETAIL_KEYS: L01 L02 L03 L04 L05
ALLOWED_COLUMNS: ROW_KEY COMPANY YEAR PERIOD DOCUMENT ITEM CURRENCY AMOUNT SNAPSHOT
EXPECTED: 5 dòng; 5 khóa; 4 chứng từ; 2000000 VND
EXCLUDED_BY_CONTRACT: CUSTOMER_ALIAS INTERNAL_NOTE và mọi dòng ngoài phạm vi
COMPONENTS: 1 bảng chi tiết; 1 trang mô tả không chứa số liệu khác
LOCATION: Kho kiểm thử do chủ dữ liệu quản lý, không phải đường dẫn công khai
LIFETIME: 7 ngày theo quy ước bài tập; thay hoặc dừng sớm khi có thay đổi
OWNER: Vai trò chủ dữ liệu của tình huống
STATUS: Chưa phân phối; chờ kiểm nội dung, audience và vòng đời
```

Không điền `STATUS: Đã an toàn` trước kiểm thử. Nếu hệ thống thực dùng mã phiên bản hoặc mã băm tệp, hồ sơ phải ghi giá trị thật được tạo từ đúng hiện vật, không chép một chuỗi minh họa từ bài.

**Điều kiện chấp nhận đầu-cuối:** sản phẩm đầy đủ của case là manifest D-A-S1-001, chín cột ở mục 5.3, bảng chi tiết L01–L05 lấy từ fixture, oracle ở mục 6.4 và hồ sơ nghiệm thu gắn đúng phiên bản. Bảng dưới tách cửa nội dung khỏi cửa phân phối; kết quả tính trên fixture không thay quan sát runtime hay phê duyệt của chủ dữ liệu.

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra bắt buộc và quyết định (Then) |
|---|---|---|
| S1, A100/2026/011/POSTED/VND, audience A-TEAM, đúng schema chín cột | Tạo mới D-A và so với oracle độc lập | Đúng L01–L05, mỗi khóa một lần, 5 dòng/4 chứng từ, net 2000000 và trị tuyệt đối 2400000 VND; signed/abs delta bằng 0. Chỉ đạt cửa nội dung fixture, chưa tự được phân phối |
| Biến thể độc lập bỏ L01 rồi thêm L06/L07/L08 | So tập khóa hai chiều trước nhìn tổng | 7 dòng, thiếu L01 và thừa ba khóa B200, net vẫn 2000000 VND; từ chối bản giao vì vừa thiếu dữ liệu hợp lệ vừa vượt audience, giữ bằng chứng tối thiểu |
| Biến thể độc lập thêm INTERNAL_NOTE rỗng hoặc đổi L02/L05 bù nhau | So schema và giá trị từng khóa | Cột cấm bị chặn dù rỗng; biến thể số có signed delta 0 nhưng abs delta 100000 VND và hai khóa sai. Không nới hợp đồng để cho qua |
| Nội dung D-A đạt nhưng audience, bản cuối hoặc cơ chế bảo vệ bắt buộc chưa xác minh | Rà manifest, bản lưu và bằng chứng ứng dụng/kho được phép | Giữ trạng thái chưa phân phối; chuyển đúng chủ hiện vật/chủ kho xác nhận rồi kiểm lại đúng phiên bản. Không suy oracle PASS thành workbook hoặc đường chia sẻ an toàn |

Các biến thể ở trên là ca riêng, không cộng dồn. Ngoại lệ thiếu dòng 0 được kiểm riêng bằng missingZero: chỉ 4 dòng/3 chứng từ dù net vẫn khớp, nên vẫn từ chối. Với hiện vật thật ngoài phạm vi được phép, dừng phân phối và báo đầu mối; không tìm cách đọc thêm dữ liệu ẩn để hoàn tất bằng chứng.

### 6.3. Quy trình kiểm nội dung không cần dữ liệu thật

1. Chốt manifest và bảng kỳ vọng độc lập từ fixture, trước khi nhìn kết quả của biến thể.
2. Tạo danh sách D-A bằng cách lấy đúng các dòng và cột cho phép. Không đưa trường cấm vào rồi chỉ xóa nhãn hiển thị.
3. So schema trước: thiếu cột bắt buộc hoặc có cột lạ đều không đạt. Trong hợp đồng này, một cột cấm có toàn giá trị rỗng vẫn là lệch schema.
4. Kiểm khóa bắt buộc không thiếu, không trùng. Khi có khóa trùng, dừng so tiền theo cặp dòng; không gộp chúng để làm biến mất lỗi.
5. So tập khóa hai chiều: thiếu đúng dòng nào, thừa đúng dòng nào. Không chỉ đếm số dòng.
6. Với các khóa so được một-một, so mọi giá trị cho phép, gồm công ty, kỳ, tiền tệ, snapshot và số tiền.
7. Kiểm tổng có dấu, dương, âm, trị tuyệt đối và số chứng từ theo cùng đơn vị.
8. Gắn kết quả với đúng hiện vật sẽ phân phối; sau lưu, đóng/mở theo quy trình ứng dụng rồi kiểm lại trước bàn giao thực.

Bước cuối chỉ là hướng dẫn thử trên sandbox khi có công cụ được phép. Đoạn JavaScript tiếp theo kiểm **đối tượng dữ liệu trong bộ nhớ**, không chứng minh cấu trúc hoặc khả năng bảo vệ một tệp Excel.

### 6.4. Oracle JavaScript chỉ dùng fixture công bố

Đoạn sau không đọc tệp, không có mạng, không gọi SAP và không tìm cache. Nó giữ tập số liệu cần cho oracle ngay trong mã để người học tự kiểm ca lệch. Số tiền VND là số nguyên nhỏ, không dùng mẫu này để suy ra độ chính xác mọi kiểu tiền thật.

```javascript
const raw = [
  ["L01","A100","011","D101","10","POSTED","VND",1200000],
  ["L02","A100","011","D101","20","POSTED","VND",300000],
  ["L03","A100","011","D102","10","POSTED","VND",-200000],
  ["L04","A100","011","D103","10","POSTED","VND",0],
  ["L05","A100","011","D104","10","POSTED","VND",700000],
  ["L06","B200","011","D201","10","POSTED","VND",900000],
  ["L07","B200","011","D202","10","POSTED","VND",-100000],
  ["L08","B200","011","D203","10","POSTED","VND",400000],
  ["L09","A100","011","D105","10","POSTED","USD",25],
  ["L10","A100","010","D106","10","POSTED","VND",800000],
  ["L11","C300","011","D301","10","POSTED","VND",500000],
  ["L12","A100","011","D107","10","DRAFT","VND",600000]
].map(([ROW_KEY,COMPANY,PERIOD,DOCUMENT,ITEM,STATE,CURRENCY,AMOUNT]) =>
  ({ROW_KEY,COMPANY,YEAR:2026,PERIOD,DOCUMENT,ITEM,STATE,CURRENCY,
    AMOUNT,SNAPSHOT:"S1"}));
const columns = ["ROW_KEY","COMPANY","YEAR","PERIOD","DOCUMENT",
                 "ITEM","CURRENCY","AMOUNT","SNAPSHOT"];
const project = r => Object.fromEntries(columns.map(k => [k,r[k]]));
const clone = rows => rows.map(r => ({...r}));
const base = raw.filter(r => r.YEAR === 2026 && r.PERIOD === "011" &&
  r.STATE === "POSTED" && r.CURRENCY === "VND");
const expected = base.filter(r => r.COMPANY === "A100").map(project);
const countKeys = rows => {
  const m = new Map();
  for (const r of rows) m.set(r.ROW_KEY,(m.get(r.ROW_KEY) || 0) + 1);
  return m;
};
function audit(rows) {
  const issues = new Set();
  const e = new Map(expected.map(r => [r.ROW_KEY,r]));
  const counts = countKeys(rows);
  const missing = [...e.keys()].filter(k => !counts.has(k));
  const extra = [...counts.keys()].filter(k => !e.has(k));
  const duplicates = [...counts].filter(([,n]) => n !== 1).map(([k]) => k);
  if (missing.length) issues.add("MISSING_KEY");
  if (extra.length) issues.add("EXTRA_KEY");
  if (duplicates.length) issues.add("DUPLICATE_KEY");
  let signedDelta = 0, absoluteDelta = 0;
  const changed = [];
  for (const r of rows) {
    const keys = Object.keys(r);
    if (keys.some(k => !columns.includes(k))) issues.add("EXTRA_COLUMN");
    if (columns.some(k => !Object.hasOwn(r,k))) issues.add("MISSING_COLUMN");
    if (!r.ROW_KEY) issues.add("INVALID_KEY");
    if (r.SNAPSHOT !== "S1") issues.add("SNAPSHOT_MISMATCH");
    if (!Number.isSafeInteger(r.AMOUNT)) issues.add("INVALID_AMOUNT");
    const ref = e.get(r.ROW_KEY);
    if (!ref || counts.get(r.ROW_KEY) !== 1) continue;
    if (columns.some(k => r[k] !== ref[k])) {
      issues.add("VALUE_MISMATCH"); changed.push(r.ROW_KEY);
    }
    if (Number.isSafeInteger(r.AMOUNT)) {
      const delta = r.AMOUNT - ref.AMOUNT;
      signedDelta += delta; absoluteDelta += Math.abs(delta);
    }
  }
  const net = rows.filter(r => r.CURRENCY === "VND" &&
    Number.isSafeInteger(r.AMOUNT)).reduce((s,r) => s+r.AMOUNT,0);
  return {pass:issues.size === 0,issues:[...issues].sort(),
          missing,extra,duplicates,changed,net,signedDelta,absoluteDelta};
}
const tests = {
  clean: clone(expected),
  missingZero: expected.filter(r => r.ROW_KEY !== "L04"),
  balancedLeak: [
    ...expected.filter(r => r.ROW_KEY !== "L01"),
    ...base.filter(r => r.COMPANY === "B200").map(project)
  ],
  forbiddenColumn: expected.map(r => ({...r,CUSTOMER_ALIAS:"SYN-ONLY"})),
  blankForbiddenColumn: expected.map(r => ({...r,INTERNAL_NOTE:""})),
  offsetValues: expected.map(r => ({...r,AMOUNT:r.AMOUNT +
    (r.ROW_KEY === "L02" ? 50000 : r.ROW_KEY === "L05" ? -50000 : 0)})),
  duplicateZero: [...clone(expected),{...expected.find(r => r.ROW_KEY === "L04")}],
  staleSnapshot: expected.map(r => ({...r,SNAPSHOT:"S0"}))
};
for (const [name,rows] of Object.entries(tests)) {
  console.log(name,JSON.stringify(audit(rows)));
}
```

`net` trong oracle chỉ là tổng các dòng có CURRENCY VND và số tiền nguyên hợp lệ. Nó vẫn không thay các lỗi schema, đơn vị hoặc khóa. Nếu có giá trị không hợp lệ, kết quả audit không đạt dù biến net vẫn có một số để điều tra. `signedDelta` và `absoluteDelta` chỉ so những khóa kỳ vọng xuất hiện đúng một lần; chúng không có nghĩa “đã so toàn bộ hiện vật” khi missing, extra hoặc duplicates khác rỗng.

### 6.5. Kết quả kỳ vọng và vì sao từng ca phải bị chặn

Các ca dưới đây **độc lập**, không cộng dồn sửa đổi:

| Ca | Quan sát tính từ fixture | Kết luận |
|---|---|---|
| clean | 5 dòng, 5 khóa, net 2000000, không lỗi | Đạt kiểm nội dung D-A trong bộ dữ liệu học tập |
| missingZero | Thiếu L04, còn 4 dòng, net vẫn 2000000 | Không đạt tính đầy đủ; không bỏ dòng 0 |
| balancedLeak | Thiếu L01, thừa L06/L07/L08; 7 dòng; net vẫn 2000000 | Không đạt cả độ phủ lẫn phạm vi audience |
| forbiddenColumn | Có CUSTOMER_ALIAS, net không đổi | Không đạt schema dù giá trị chỉ là chuỗi giả lập |
| blankForbiddenColumn | Có INTERNAL_NOTE rỗng ở các dòng | Không đạt schema đã chốt; không tự nới hợp đồng |
| offsetValues | L02 tăng 50000, L05 giảm 50000; signed delta 0, abs delta 100000 | Không đạt tính đúng theo khóa |
| duplicateZero | L04 lặp, 6 dòng, net vẫn 2000000 | Không đạt khóa/tần suất; chưa được kết luận so dòng hợp lệ |
| staleSnapshot | Các dòng có S0 thay S1; số tiền không đổi | Không đạt mốc dữ liệu; bằng số không làm hai snapshot đồng nhất |

Đặc biệt, `balancedLeak` không chứng minh một lỗ hổng hay phương thức vượt quyền. Nó là đầu ra giả lập do tác giả chủ động dựng để kiểm rằng bộ nghiệm thu bắt được một bản giao sai. Khi gặp hiện vật thật có dấu hiệu ngoài phạm vi, người kiểm không tiếp tục khai thác hoặc lan truyền nội dung; giữ bằng chứng tối thiểu và chuyển đúng đầu mối.

## 7. Từ bảng dữ liệu tới workbook: kiểm những gì oracle không biết

### 7.1. Cửa schema không phải cửa hiện vật

Oracle chỉ nhìn các object được đưa vào hàm. Nó không biết workbook có thêm trang, giá trị dán tay, chú thích, đối tượng hay kết nối khác hay không. Vì vậy phải gắn ba loại bằng chứng:

- **Bằng chứng đầu vào:** phạm vi trích được duyệt và danh sách cột đi vào bước dựng bản giao.
- **Bằng chứng xây hiện vật:** manifest thành phần do tác giả tạo; có hay không thành phần có thể mang dữ liệu bổ sung.
- **Bằng chứng bản cuối:** kiểm đúng phiên bản đã lưu bằng chức năng ứng dụng được phép, không chỉ bảng nguồn trước khi lưu.

Ưu tiên một thiết kế đơn giản phù hợp mục đích: D-A không cần mô hình rộng quyền hoặc kết nối refresh thì không đưa các thành phần đó vào. Sự đơn giản giảm bề mặt phải chứng minh, không làm mất trách nhiệm kiểm tra.

### 7.2. Dùng chức năng kiểm tài liệu trên bản của mình

Microsoft mô tả **Document Inspector** để hỗ trợ tìm và loại thông tin không mong muốn trước chia sẻ, đồng thời lưu ý có loại thông tin công cụ không thể tự loại. Người tạo có thể dùng nó trên bản sao được phép kiểm, xem báo cáo kết quả, xử lý theo chính sách rồi kiểm lại. Không coi một lần chạy công cụ là chứng nhận mọi nội dung đã được loại. [Microsoft: Remove hidden data and personal information by inspecting documents, presentations, or workbooks](https://support.microsoft.com/en-us/office/collab-files/remove-hidden-data-and-personal-information-by-inspecting-documents-presentations-or-workbooks).

Trong tình huống này, nếu manifest của bản làm việc quá phức tạp hoặc không xác nhận được phần còn lại, cách xử lý là **dừng phân phối và dựng lại D-A từ tập tối thiểu**, không tìm cách trích xuất nội dung ẩn để xem còn bí mật gì. Bài không cung cấp thao tác giải nén workbook, đọc cache hoặc khôi phục thông tin đã xóa.

### 7.3. Thử mẫu T-EMPTY qua hai thời điểm

Bài đặt điều kiện mẫu sạch nghiêm hơn một ảnh chụp trang trống:

| Thời điểm | Điều kiện thử tổng hợp | Kỳ vọng đã chốt |
|---|---|---|
| Trước refresh | Mở đúng bản mẫu cuối bằng ứng dụng và danh tính thử đã cho phép | Không có số liệu nghiệp vụ đã lưu thuộc A100 hoặc B200; chỉ bố cục/hướng dẫn được duyệt |
| Refresh với U_A | Nguồn và phiên thử cùng S1, đúng phạm vi mục tiêu | Nhận L01–L05; không L06–L08; tổng 2000000 VND |
| Refresh với U_AB | Phiên riêng, cùng hợp đồng báo cáo | Nhận L01–L08; tổng 3200000 VND |
| Refresh bị từ chối | Danh tính thử không có quyền nguồn theo ca được chuẩn bị | Ghi lỗi truy cập/không refresh; không gọi số cũ là kết quả mới |
| Lưu bản sau refresh | Theo chính sách loại bản được phép của tình huống | Không tự tiếp tục phân phối bản chứa số vừa nạp như mẫu sạch |

Những kiểm tra này chỉ được thực hiện với tài khoản đã được chuẩn bị; không tự tạo, mượn phiên hoặc đổi quyền. Kết quả “U_A không thấy B200 sau refresh” cũng chưa chứng minh trạng thái trước refresh của một bản được người khác lưu là an toàn. Hai mốc phải được quan sát riêng trên bản phù hợp.

### 7.4. Không dùng thất bại refresh làm bằng chứng đã dọn dữ liệu

Một hộp báo không đăng nhập được chỉ chứng minh tác vụ đó không hoàn thành theo quan sát. Nó không nói mọi số đã lưu biến mất. Tương tự, chuyển sang chế độ offline hoặc đóng ứng dụng không phải thao tác được mặc định làm sạch hiện vật.

Trong bài, nếu bản thử còn hiện giá trị cũ khi refresh không thành công, ghi hai trạng thái: **refresh thất bại** và **bản vẫn có dữ liệu đã lưu**. Đừng sửa tổng thành 0, và đừng đặt thông báo “không có giao dịch” lên một lỗi truy cập. Với dữ liệu thật, dừng chia sẻ và yêu cầu chủ hiện vật xử lý theo thiết kế mẫu sạch.

## 8. Ngăn rủi ro từ bản tổng hợp và audience giao nhau

### 8.1. Tổng hợp không tự đồng nghĩa được phép công bố

S-AB chỉ có hai dòng nhưng vẫn chứa số kinh doanh của A100/B200. Nó được giao cho MGMT-AB vì hợp đồng cho phép, không phải vì số dòng ít. Một người chỉ được thấy A100 không tự được xem tổng 3.200.000 VND của hai công ty.

Phép suy luận đơn giản từ các số trong bài cho thấy vì sao phải xét audience: nếu có tổng A100/B200 và tổng riêng A100 trên cùng phạm vi, hiệu là 1.200.000 VND của B200. Đây là lý do chủ dữ liệu cần duyệt tập báo cáo mà một audience cùng nhận, không chỉ duyệt từng tệp riêng lẻ. Bài không khuyến khích thu thập thêm báo cáo ngoài quyền để suy ra dữ liệu thật.

Một tiêu chí như “nhóm nhỏ cần xử lý thế nào” phải do chính sách công bố của tổ chức xác định. Không tự đặt một ngưỡng số dòng rồi tuyên bố mọi tổng ở trên ngưỡng đó đã ẩn danh hoặc an toàn.

### 8.2. Dữ liệu bổ sung cũng có thể đổi mức nhạy cảm

Một bản giao chỉ gồm mã nội bộ vẫn có thể liên hệ được với thông tin mà người nhận đã có. Trong bài không có dữ liệu thật và alias là giả, nhưng bài học thiết kế vẫn là: danh sách cột được duyệt phải dựa trên mục đích sử dụng và audience, không chỉ kiểm xem có cột tên hoặc số điện thoại hay không.

Với S-AB, giữ `COMPANY/YEAR/PERIOD/CURRENCY/SNAPSHOT` là cần để đọc đúng số; loại khóa dòng vì người nhận không cần đối chiếu chi tiết. Với D-A, giữ khóa dòng lại là yêu cầu chức năng. Không có một danh sách “xóa mọi mã là an toàn” áp được cho cả hai.

### 8.3. Không đánh đổi tính đúng để làm báo cáo có vẻ kín

- Không trộn VND với USD để giảm số dòng.
- Không bỏ dấu âm hoặc làm tròn tùy ý để “khó nhận ra giao dịch”.
- Không bỏ L04 chỉ vì số tiền 0.
- Không thay `NULL` hay lỗi quyền bằng 0 để che trạng thái.
- Không xóa kỳ hoặc snapshot làm người nhận hiểu tổng cũ là tổng hiện tại.

Nếu cần giảm chi tiết hoặc công bố một chỉ tiêu khác, phải thiết kế lại hợp đồng và tính lại kết quả kỳ vọng. Không sửa số trong bản xuất rồi giữ nhãn là số đối chiếu chứng từ gốc.

## 9. Thu hồi, hết hạn và thay đổi quyền: kiểm theo từng hiện vật

### 9.1. Một dòng thời gian học tập

Tình huống D-A có quy ước sau, tất cả theo UTC+07:00:

| Mốc | Sự kiện giả lập | Điều phải phân biệt |
|---|---|---|
| 17/12/2026 09:00 | Tạo bản D-A từ S1 cho A-TEAM | Quyền lúc tạo và quyền với bản được lưu |
| 18/12/2026 10:00 | U_A hết nhiệm vụ, chủ quản yêu cầu dừng quyền tương lai | Quyền truy vấn mới và quyền với bản D-A đã phát hành |
| Sau yêu cầu dừng | Người quản lý xử lý phạm vi truy cập kho theo phê duyệt | Liên kết quản lý và bản sao đã ra ngoài kho |
| 24/12/2026 09:00 | Hết hạn dùng 7 ngày của tình huống | Hạn nghiệp vụ không tự trở thành cơ chế khóa tệp |
| Khi thay bằng S2 | Có sản phẩm mới được duyệt riêng | Bản cũ được đánh dấu/thay thế và xử lý theo chính sách |

Không gọi một mốc là “đã xóa toàn bộ dữ liệu” nếu chỉ mới có yêu cầu dừng. Nếu việc thu hồi kỹ thuật chưa được kiểm chứng, hồ sơ phải ghi “đã yêu cầu/chưa xác minh”, cùng người chịu trách nhiệm và phạm vi còn mở.

### 9.2. Cặp ca trước và sau, không chỉ một lỗi truy cập

Thiết kế ca REV-01 cho sandbox đã được quản trị viên chuẩn bị:

- **Trước thay đổi:** U_A đọc nguồn trong phạm vi A100 theo fixture; bản D-A nằm ở nơi quản lý đúng audience.
- **Sau thay đổi được duyệt:** kiểm truy vấn mới bằng chính danh tính mục tiêu theo quy trình; ghi nhận bị từ chối hoặc phạm vi mới như kỳ vọng.
- **Với bản quản lý:** bên quản lý kiểm quyền mở phiên bản D-A qua đường chia sẻ mục tiêu bằng danh tính thử phù hợp.
- **Với bản sao:** đối chiếu sổ phân phối và yêu cầu xử lý theo quy trình. Không lấy việc kho chặn truy cập để kết luận bản sao đã tải cũng bị chặn.

Không tự tắt bảo vệ, đổi định dạng hoặc dùng bản không được quản lý để “kiểm tra lại”. Nếu cần thử chính sách mã hóa/thu hồi tệp, bộ phận quản trị thiết lập một ca tổng hợp riêng với cơ chế, client và điều kiện xác thực rõ; chỉ kết luận trong phạm vi đã quan sát.

### 9.3. Lưu giữ bằng chứng không có nghĩa giữ toàn bộ dữ liệu

Hồ sơ đối chiếu có thể cần lưu lâu hơn bản chi tiết. Chọn bằng chứng tối thiểu: mã hiện vật, phiên bản, hợp đồng, số lượng, tổng theo nhóm, kết quả kiểm tra và người duyệt. Không tự giữ thêm một bản chi tiết đầy đủ dưới tên “log” để chứng minh đã xóa bản kia.

Nếu có yêu cầu bảo toàn dữ liệu phục vụ điều tra hoặc kiểm tra nội bộ, chủ dữ liệu và người quản trị quyết định nơi lưu và audience của bằng chứng. Người làm bài không xóa dữ liệu thật, lịch sử hoặc nhật ký. Bảy ngày của tình huống không phải lệnh vượt chính sách lưu trữ đang áp dụng.

## 10. Ma trận nghiệm thu cho cả đường phân phối

Mỗi ca cần chỉ ra **điều kiện chuẩn bị, kết quả kỳ vọng, quan sát thực và phạm vi kết luận**. Ma trận này chưa có quan sát thực từ sandbox; các kết quả ở mục 6 là mô phỏng trên object dữ liệu.

| Mã ca | Điều kiện và thao tác trong sandbox được duyệt | Kỳ vọng | Không được kết luận quá mức |
|---|---|---|---|
| EX-01 | D-A được dựng từ tập tối thiểu S1 | 5 khóa, đúng 9 cột, 4 chứng từ, 2000000 VND | Chưa xác nhận bảo vệ tệp từ oracle bộ nhớ |
| EX-02 | Biến thể thiếu L04 | Bị chặn vì thiếu khóa dù tổng bằng nhau | Không chấp nhận bỏ dòng 0 |
| EX-03 | Biến thể balancedLeak | Phát hiện thiếu L01, thừa ba khóa B200 | Không quy nguyên nhân cho SAP khi chỉ có đầu ra sai |
| EX-04 | D-A thêm trường cấm có giá trị hoặc rỗng | Cả hai đều lệch schema | Không cho phép cột lạ bằng quyết định của người kiểm |
| EX-05 | D-A hai số tiền bù trừ sai | Hai khóa sai, abs delta 100000 | Net delta 0 không đủ |
| EX-06 | T-EMPTY trước refresh | Không có số liệu nghiệp vụ đã lưu trong bản được kiểm | Trang đầu trắng chưa đủ chứng minh toàn hiện vật |
| EX-07 | T-EMPTY refresh dưới U_A | Chỉ A100 đúng bộ số S1 | Không dùng U_AB thay U_A |
| EX-08 | T-EMPTY refresh dưới U_AB | A100/B200 đúng bộ số S1 | Không đưa bản đã nạp AB cho A-TEAM |
| EX-09 | Refresh thất bại theo ca quyền đã chuẩn bị | Ghi lỗi riêng, không công bố số cũ là mới | Không gọi lỗi là giao dịch bằng 0 |
| EX-10 | Đường xuất không được phê duyệt cho vai trò mục tiêu | Bị chặn theo cấu hình đã được quản trị xác nhận | Không thử né bằng định dạng khác |
| EX-11 | Đường xuất được phép, nếu yêu cầu bảo vệ tệp | Đúng loại tệp, đúng cơ chế bảo vệ, đúng audience qua thử nghiệm | Nhãn trên báo cáo không thay thử hiện vật |
| EX-12 | S-AB cho MGMT-AB | Hai nhóm, đúng cột tổng hợp, không khóa dòng | Không suy “tổng hợp” là công khai |
| EX-13 | V_EXT thử đường quản lý theo kịch bản đã chuẩn bị | Không nhận quyền mở bản giao | Không gửi dữ liệu thật cho bên ngoài để thử |
| EX-14 | Thay đổi quyền U_A đã được duyệt | Quyền mới tại nguồn và kho kiểm riêng | Không mặc định các bản sao biến mất |
| EX-15 | Hết hạn hoặc thay bằng S2 | Xử lý bản cũ theo chính sách và có xác nhận | Không tự xóa dữ liệu/nhật ký ngoài phạm vi |
| EX-16 | Lưu và mở lại đúng phiên bản bản giao | Nội dung, nhãn phạm vi, trạng thái và manifest khớp | Không kiểm một bản rồi giao bản khác |

**Cổng dừng:** thiếu phê duyệt audience, có dữ liệu ngoài hợp đồng, không biết hiện vật có phần lưu bổ sung gì, không xác minh được cơ chế bảo vệ bắt buộc hoặc không gắn được kết quả với bản cuối. Khi có một trong các điều kiện này, bản giao chưa được phát hành. Không cần chứng minh đã có người lạm dụng mới được dừng.

## 11. Khi kiểm tra phát hiện dấu hiệu lộ dữ liệu

### 11.1. Phản ứng theo mức bằng chứng

Trong fixture, dấu hiệu là ba khóa B200 trong D-A. Với dữ liệu thật, không mở rộng tìm kiếm, không xuất thêm, không gửi toàn bộ tệp vào nhóm chat để hỏi. Làm theo quy trình nội bộ và giữ thông tin tối thiểu cần cho đầu mối xử lý.

Một ghi nhận hữu ích gồm:

- Mã bản giao, phiên bản, đường phân phối được phép báo cáo.
- Audience dự kiến và loại lệch: ngoài công ty, ngoài cột, sai phiên bản hoặc bản cũ còn được phân phối.
- Số lượng và phạm vi ảnh hưởng sơ bộ, tách rõ điều đã biết và điều chưa biết.
- Ca kiểm, snapshot và điều kiện tái lập bằng dữ liệu tổng hợp nếu có thể.
- Hành động đã thực hiện trong thẩm quyền, chẳng hạn tạm giữ bản chưa gửi; người đã được báo theo quy trình.

Không đưa token, mật khẩu, chuỗi kết nối đầy đủ hoặc danh sách dữ liệu nhạy cảm vào biên bản chat. Không tự kết luận có tấn công khi bằng chứng mới chỉ là một bản xuất sai.

### 11.2. Sửa nguyên nhân đúng lớp

| Lệch được quan sát | Hướng điều tra được phép | Cách “sửa” không đủ |
|---|---|---|
| Tập nguồn cho bản giao quá rộng | Kiểm hợp đồng trích và bước dựng hiện vật tối thiểu | Đổi slicer ở trang đầu |
| Đúng dòng nhưng thừa cột | Sửa schema đầu vào bản giao, nghiệm thu lại | Đổi màu chữ hoặc ẩn cột |
| Tệp có nội dung ngoài manifest | Tác giả dựng lại bản đơn giản từ đầu vào đã duyệt hoặc xử lý theo công cụ hỗ trợ | Xác nhận an toàn vì chưa ai phản ánh |
| Sai audience ở kho chia sẻ | Chủ kho xử lý cấp quyền theo phê duyệt, kiểm lại bằng danh tính thử | Đổi tên tệp thành “confidential” |
| Mẫu chứa dữ liệu đã lưu của tác giả | Tác giả áp dụng đúng chức năng sản phẩm và kiểm trước/sau refresh | Chỉ đăng xuất |
| Bản cũ vẫn được dùng sau thay đổi | Xử lý phiên bản, sổ phân phối và vòng đời theo chính sách | Chỉ tạo bản mới rồi bỏ qua bản cũ |

Người kiểm thử đề xuất và cung cấp bằng chứng; người có thẩm quyền quyết định thay cấu hình hoặc quyền. Sau sửa, chạy lại cả ca đạt lẫn ca không đạt có liên quan, không chỉ mở đúng một trang thấy tổng hợp lý.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa có thể kiểm chứng |
|---|---|---|
| “Đã lọc A100 nên file chỉ có A100” | Bộ lọc giao diện không phải hợp đồng nội dung toàn bản giao | Dựng bản tối thiểu, so khóa và kiểm đúng hiện vật |
| “Tổng đúng nên không có B200” | Ca balancedLeak giữ tổng bằng 2000000 | So thiếu/thừa theo tập khóa và phạm vi công ty |
| “Dòng 0 không quan trọng” | L04 là một dòng hợp lệ dù không đổi tổng | Giữ khóa/tần suất và số chứng từ |
| “Chỉ cần xóa tên khách hàng” | Cột khác và mức chi tiết vẫn có thể ngoài mục đích | Danh sách cột cho phép và phê duyệt audience |
| “Khóa sheet là bảo vệ dữ liệu” | Chống sửa ô không tương đương giới hạn người được biết dữ liệu | Tối thiểu hóa và cơ chế bảo vệ truy cập phù hợp |
| “Đăng xuất là xóa số đã lưu” | Hai trạng thái khác nhau; cần thao tác sản phẩm phù hợp | Kiểm mẫu trước refresh và sau refresh riêng |
| “Live thì không có gì phải quản lý” | Hiện vật người nhận mở vẫn cần hợp đồng và kiểm bản cuối | Ghi loại bản, trạng thái lưu và khả năng refresh |
| “Nhãn trên báo cáo đi theo mọi định dạng” | Đường xuất và bảo vệ có điều kiện | Kiểm đúng hiện vật; không đổi sang đường chưa được duyệt |
| “Thu hồi SAP là thu hồi mọi bản sao” | Truy vấn tương lai và bản đã phát hành là hai bề mặt | Theo dõi nguồn, kho và bản sao tách biệt |
| “Đã chạy oracle là workbook an toàn” | Oracle không biết cấu trúc tệp | Kết hợp dữ liệu, manifest và kiểm ứng dụng được phép |
| “Có cột cấm rỗng thì vẫn đạt” | Schema thay đổi và có thể được điền ở bản kế tiếp | Giữ đúng hợp đồng; thay đổi phải được duyệt |
| “Xóa hết ngay để không còn dấu vết” | Có thể xóa ngoài thẩm quyền hoặc làm mất bằng chứng cần giữ | Dừng phân phối, báo đầu mối, xử lý theo chính sách |

## Bài thực hành

Các bài dùng riêng fixture ở mục 5. Không cần tài khoản SAP, không tạo hoặc chia sẻ tệp chứa dữ liệu thật. Đề bài và phần tự đối chiếu được tách để người học có thể tự làm trước.

### Bài 1. Chọn đúng bản giao

U_AB vừa hoàn thành đối chiếu hai công ty. A-TEAM chỉ cần chi tiết A100; MGMT-AB chỉ cần tổng theo công ty. Hãy chỉ ra hiện vật cần tạo cho từng nhóm, danh sách khóa hoặc khóa nhóm, cột phải loại và ít nhất hai bằng chứng trước phân phối. Có thể dùng cùng một workbook với hai slicer rồi gửi cả hai nhóm không? Giải thích theo hợp đồng của bài.

<details>
<summary>Tự đối chiếu Bài 1</summary>

A-TEAM nhận D-A riêng, đúng L01–L05 và chín cột cho phép. MGMT-AB nhận S-AB riêng với hai nhóm A100/B200 và bảy cột tổng hợp ở mục 5.3. Cả hai không có CUSTOMER_ALIAS/INTERNAL_NOTE; S-AB còn không có ROW_KEY/DOCUMENT/ITEM. Cần kết quả kiểm nội dung đúng phiên bản và bằng chứng audience/nơi lưu/vòng đời đã được duyệt. Không dùng một workbook rộng quyền chỉ đổi slicer làm hai sản phẩm, vì trạng thái giao diện không chứng minh nội dung hiện vật thỏa hai hợp đồng khác nhau.

</details>

### Bài 2. Tổng không phát hiện được hai kiểu lỗi

Tính lại số dòng và tổng khi: (a) bỏ riêng L04 khỏi D-A; (b) bỏ L01 rồi thêm L06/L07/L08. Nêu các cờ audit tương ứng. Vì sao chỉ so 2.000.000 VND không đủ ở cả hai trường hợp?

<details>
<summary>Tự đối chiếu Bài 2</summary>

(a) Còn 4 dòng và 3 chứng từ, tổng vẫn 2.000.000 vì L04 bằng 0. Có MISSING_KEY=L04. (b) Còn bốn dòng A100 và thêm ba dòng B200, tổng 7 dòng; phần A100 còn 800.000, B200 thêm 1.200.000, tổng vẫn 2.000.000. Có MISSING_KEY=L01 và EXTRA_KEY=L06/L07/L08. Trường hợp thứ hai vừa thiếu dữ liệu hợp lệ vừa chứa dữ liệu ngoài audience; không chấp nhận chỉ vì số tiền bù nhau.

</details>

### Bài 3. Đổi cột và đổi số bù trừ

Một biến thể thêm INTERNAL_NOTE rỗng. Một biến thể khác giữ schema nhưng đổi L02 thành 350000 và L05 thành 650000. Hãy tính signed delta và abs delta cho biến thể số; quyết định cả hai biến thể đạt hay không. Nếu người lập báo cáo muốn thêm STATE, họ phải làm gì?

<details>
<summary>Tự đối chiếu Bài 3</summary>

Cột INTERNAL_NOTE rỗng vẫn vi phạm danh sách cho phép, audit có EXTRA_COLUMN. Với biến thể số, delta L02 là +50.000 và L05 là -50.000; signed delta bằng 0 nhưng abs delta bằng 100.000, có VALUE_MISMATCH ở hai khóa. Cả hai đều không đạt. Thêm STATE cần thay hợp đồng được chủ dữ liệu duyệt, cập nhật schema/kỳ vọng và nghiệm thu lại; người kiểm không tự coi cột đó vô hại rồi cho qua.

</details>

### Bài 4. Mẫu đã đăng xuất

Tác giả mô phỏng nói: “Tôi đã Sign Out khỏi SAP add-in, vậy T-EMPTY sạch.” Mẫu còn hiện số liệu của lượt trước. Bạn cần phân biệt những trạng thái nào, ai xử lý và cần các phép thử nào? Không nêu cách đọc dữ liệu ẩn hoặc cache.

<details>
<summary>Tự đối chiếu Bài 4</summary>

Phân biệt đăng xuất, dữ liệu đã lưu và refresh bằng danh tính người nhận. Tác giả dùng đúng chức năng dọn dữ liệu của sản phẩm/phiên bản đã xác minh và kiểm các thành phần do mình tạo; không coi Sign Out là dọn dữ liệu. Kiểm trước refresh không có số liệu nghiệp vụ; sau refresh U_A đúng A100, U_AB đúng A100/B200 trong hai phiên thử được phép. Nếu không xác minh được trạng thái toàn hiện vật, dừng phân phối hoặc dựng lại mẫu tối thiểu. Không cần và không được trích cache ngoài quyền để chứng minh.

</details>

### Bài 5. Quyền thay đổi sau khi phát hành

D-A đã được duyệt ngày 17/12. Ngày 18/12, U_A hết nhiệm vụ. Bạn chỉ có bằng chứng truy vấn mới bị từ chối; chưa có xác nhận của kho chia sẻ hoặc người quản lý bản sao. Hãy viết một kết luận hai câu, tách rõ điều đã biết với điều chưa được xác minh.

<details>
<summary>Tự đối chiếu Bài 5</summary>

Có thể viết: “Đã xác nhận truy vấn mới dưới U_A bị từ chối trong đường thử và thời điểm đã ghi. Chưa xác minh việc dừng truy cập bản D-A ở kho chia sẻ và xử lý bản sao đã phát hành; cần chủ kho/chủ dữ liệu hoàn tất theo sổ phân phối trước khi kết luận thu hồi bản giao.” Không ghi “đã thu hồi toàn bộ dữ liệu”, không tự xóa lịch sử hoặc bằng chứng.

</details>

### Bài 6. Phát hiện nội dung ngoài phạm vi

Trong ca tổng hợp EX-03, người kiểm thấy ba khóa B200 trong D-A. Hãy nêu nội dung tối thiểu của báo cáo ngoại lệ, cổng dừng, hướng sửa phù hợp và ca cần chạy lại. Có nên gửi toàn bộ workbook vào nhóm chat nhiều người để hỏi nhanh không?

<details>
<summary>Tự đối chiếu Bài 6</summary>

Giữ bản chưa phân phối; ghi mã/phiên bản hiện vật, hợp đồng A-TEAM, ca kiểm, snapshot, thiếu L01/thừa ba khóa B200 và tổng vẫn bằng nhau. Với dữ liệu thật, báo đầu mối theo quy trình bằng bằng chứng tối thiểu, không gửi toàn workbook rộng audience. Hướng sửa là kiểm bước trích/dựng hiện vật, tạo lại D-A từ tập tối thiểu rồi kiểm schema, khóa hai chiều, giá trị, tổng, bản cuối và audience. Chạy lại clean cùng ca thiếu dòng 0, balancedLeak, cột lạ và các ca vòng đời liên quan. Không quy kết đã có tấn công hay tự thay quyền nguồn chỉ từ kết quả sai này.

</details>

## Câu hỏi tự kiểm tra

1. Một người được xem số liệu trong SAP có tự được gửi bản Excel cho đồng nghiệp không?
2. Vì sao quyền truy vấn và quyền mở bản xuất là hai bề mặt phải quản lý riêng?
3. Bảo vệ sheet, nhãn độ nhạy và quyền đọc tại nguồn giải quyết cùng một việc không?
4. Một bản tổng hợp hai dòng có tự trở thành dữ liệu công khai không?
5. Oracle trong bài có thể chứng minh gì, và không chứng minh được gì về workbook?
6. Khi refresh thất bại nhưng còn số cũ, phải ghi nhận những trạng thái nào?
7. Vì sao cần giữ snapshot và khóa truy vết dù đang tối thiểu hóa dữ liệu?
8. Sau đổi quyền, khi nào được kết luận bản giao đã được thu hồi trong phạm vi kiểm thử?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Không. Cần hợp đồng mục đích, audience, loại bản giao và đường phân phối đã được phép; quyền xem không tự là quyền phân phối tiếp.
2. Một bên quyết định đọc mới ở hệ nguồn, bên kia liên quan hiện vật đã lưu và nơi người nhận truy cập. Phải gắn bằng chứng với từng hiện vật và đường đọc.
3. Không. Chống sửa, phân loại/bảo vệ tệp theo cơ chế được hỗ trợ và giới hạn đọc tại nguồn có vai trò khác nhau; không lấy một lớp thay cho mọi lớp còn lại.
4. Không. Cần xét nội dung, audience và tập báo cáo họ được nhận. Trong bài S-AB chỉ dành MGMT-AB theo phê duyệt.
5. Nó so các object giả lập với hợp đồng D-A: schema, khóa, giá trị và tổng. Nó không đọc Excel, không kiểm cache, cấu trúc hiện vật, cơ chế nhãn hoặc quyền mở ở kho.
6. Ghi refresh thất bại và hiện vật vẫn có giá trị đã lưu nếu quan sát thấy. Không gọi số cũ là dữ liệu mới, không gọi lỗi quyền là không phát sinh giao dịch.
7. Tối thiểu hóa phải giữ đủ cho mục đích hợp lệ. Khóa và snapshot cho phép giải thích số tiền, kiểm thiếu/thừa và phân biệt bản cũ; xóa tùy tiện làm mất khả năng đối chiếu.
8. Khi các bề mặt trong hợp đồng thu hồi đã có kết quả phù hợp: nguồn, kho/bản quản lý và xử lý các bản sao theo chính sách, với phạm vi chưa xác minh được ghi rõ. Không suy rộng một lỗi truy cập thành xóa mọi bản sao.

</details>

## Checklist nghiệm thu trước bàn giao

- [ ] Mục đích, audience, grain và loại hiện vật được phê duyệt riêng, không suy từ quyền người tạo.
- [ ] Phạm vi nguồn cố định công ty, năm/kỳ, trạng thái, currency và snapshot.
- [ ] Danh sách cột cho phép tường minh; không dùng ẩn cột làm cách loại dữ liệu.
- [ ] D-A có đủ L01–L05, không khóa thừa/trùng và không mất dòng số tiền 0.
- [ ] Số tiền theo khóa đúng; kiểm cả signed và abs delta, không chỉ net.
- [ ] D-A đúng 5 dòng/4 chứng từ/2000000 VND, không trộn USD hoặc kỳ khác.
- [ ] S-AB có đúng hai khóa nhóm và không chứa chi tiết ngoài hợp đồng tổng hợp.
- [ ] Manifest bao quát các thành phần tác giả đã đưa vào bản giao; phần chưa xác minh làm dừng phân phối.
- [ ] Kiểm đúng phiên bản đã lưu và sẽ giao, không chỉ bảng dữ liệu trước lưu.
- [ ] Với mẫu sạch, trạng thái trước refresh và sau refresh theo U_A/U_AB được kiểm riêng.
- [ ] Vai trò, danh tính và cấu hình xuất đã được xác nhận theo đúng sản phẩm/đường dùng; không dùng quyền biên tập thay người xem.
- [ ] Cơ chế bảo vệ bắt buộc đã được thử trên đúng loại hiện vật; không suy nhãn báo cáo đi theo mọi định dạng.
- [ ] Kho chia sẻ, audience, sổ phân phối, hạn dùng và người xử lý thay đổi được ghi rõ.
- [ ] Thu hồi nguồn, bản quản lý và bản sao được theo dõi riêng; không tuyên bố điều chưa được xác minh.
- [ ] Bằng chứng đủ tái lập nhưng tối thiểu, không chứa secret hay dữ liệu thật ngoài phạm vi.
- [ ] Chưa chạy runtime được ghi rõ; không đổi kết quả fixture thành biên bản nghiệm thu hệ thống thật.

## 12. Tổng kết

Ngăn lộ dữ liệu qua Excel và BI ngoài SAP bắt đầu từ việc xác định **bản nào được giao cho ai**, không bắt đầu từ việc giấu bớt một vài cột. Quyền tại nguồn, dữ liệu được lưu trong hiện vật và quyền mở/phân phối hiện vật là những điểm cần bằng chứng riêng.

Trong tình huống này, D-A chỉ đạt khi có đúng năm khóa A100, đúng chín cột, đúng S1 và đúng số tiền từng dòng. Tổng 2.000.000 VND không phát hiện được mất dòng 0, sai lệch bù trừ hoặc dữ liệu B200 được thêm thay cho L01. Sau cửa nội dung còn phải kiểm bản cuối, audience, trạng thái mẫu/refresh và vòng đời theo hợp đồng.

Kết luận tốt nêu rõ đã kiểm gì, trên hiện vật nào, dưới danh tính nào và phần nào chưa xác minh. Khi thiếu bằng chứng, giữ bản chưa phân phối và xử lý đúng đầu mối; không nới quyền, đổi đường xuất hoặc tìm cách đọc dữ liệu ẩn để làm một ca kiểm có vẻ đạt.

## Tài liệu tham khảo

Nguồn sản phẩm dưới đây là tài liệu chính thức được tra cứu cho bài. Fixture, chính sách bảy ngày, manifest, oracle và ma trận kiểm thử là nội dung học tập tự xây dựng, không phải cấu hình mặc định hay quy trình bắt buộc do SAP/Microsoft ban hành.

1. [SAP — Analyzing Data: SAP Analytics Cloud, add-in for Microsoft Excel](https://help.sap.com/doc/e2ff95c954254f8db615df109ecaecdf/cloud/en-US/analyzing_data_cloud_en.pdf): bản 26/11/2026, mục Sign Out và Save and open workbooks; phân biệt đăng xuất, dọn dữ liệu và refresh.
2. [SAP — What is SAP Analysis for Microsoft Office, edition for SAP Analytics Cloud](https://help.sap.com/docs/SAP_ANALYSIS_OFFICE_CLOUD/b25c777a2c8c4e3da2f472cce24f289c?locale=en-US&state=PRODUCTION&version=2.8.28.0): phạm vi sản phẩm và thuộc tính Remove Data Before Saving; không nhầm với họ add-in khác.
3. [SAP — Export Models and Data](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/986358761788405e938e68204723676c.html): tùy chọn mô hình và giới hạn theo loại/đường xuất; nội dung xác minh qua chỉ mục chính thức khi SAP Help tương tác không hiện văn bản.
4. [Microsoft — Export data from a Power BI visualization](https://learn.microsoft.com/en-us/power-bi/visuals/power-bi-visualization-export-data): các lựa chọn và hạn chế xuất, quan hệ với quyền và RLS.
5. [Microsoft — Export and sharing settings](https://learn.microsoft.com/en-us/fabric/admin/service-admin-portal-export-sharing): phạm vi quản trị tenant của các đường phân phối.
6. [Microsoft — Row-level security with Power BI](https://learn.microsoft.com/en-us/fabric/security/service-admin-row-level-security): giới hạn theo vai trò workspace khi chọn danh tính kiểm thử.
7. [Microsoft — Sensitivity labels in Power BI](https://learn.microsoft.com/en-us/fabric/enterprise/powerbi/service-security-sensitivity-label-overview): vai trò nhãn, bảo vệ tệp và đường xuất được hỗ trợ.
8. [Microsoft — Create Excel workbooks with refreshable Power BI data](https://learn.microsoft.com/en-us/power-bi/collaborate-share/office-integration/service-analyze-in-excel): hai đường workbook có kết nối và các điều kiện sử dụng.
9. [Microsoft — Protection and security in Excel](https://support.microsoft.com/en-us/excel/protection-and-security-in-excel): phân biệt bảo vệ sheet, cấu trúc workbook và quyền mở tệp.
10. [Microsoft — Remove hidden data and personal information by inspecting documents, presentations, or workbooks](https://support.microsoft.com/en-us/office/collab-files/remove-hidden-data-and-personal-information-by-inspecting-documents-presentations-or-workbooks): công cụ kiểm tài liệu của tác giả và giới hạn; không thay hợp đồng hiện vật tối thiểu.
