# Xác minh giao diện kết nối được nguồn SAP hỗ trợ

> **Trọng tâm bài học:** Xác minh cả đường tiêu thụ từ đúng đối tượng SAP tới đúng công cụ, chế độ và danh tính, thay vì chỉ thử mở kết nối. **Nguyên tắc cốt lõi:** Chỉ giữ ứng viên có căn cứ từ hai phía và kiểm chứng dữ liệu, ngữ nghĩa, quyền cùng đường vận hành trước khi chấp nhận; phần chưa có bằng chứng phải giữ trạng thái chưa xác minh.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Mô tả một đường tiêu thụ bằng đủ nguồn, đối tượng, giao diện, connector, chế độ dữ liệu, danh tính và nơi chạy.
- Phân biệt khả năng mở kết nối với hỗ trợ chính thức, tính đúng ngữ nghĩa và mức sẵn sàng vận hành.
- Tìm bằng chứng từ cả tài liệu SAP lẫn tài liệu công cụ tiêu thụ, theo đúng phiên bản và nền tảng.
- Thiết kế phép đối chiếu số dòng, khóa, đơn vị tiền và phạm vi quyền cho một mẫu chứng từ.
- Ghi kết luận có điều kiện: được tài liệu mô tả, đã kiểm thử, chưa xác minh hoặc loại khỏi phạm vi.
- Không thay một analytic model hay BW query bằng bảng hoặc view bên dưới mà vẫn tuyên bố giữ nguyên hợp đồng báo cáo.

## 1. Bối cảnh và đầu ra

Một báo cáo Excel hay Power BI có thể mở được kết nối nhưng vẫn đọc sai lớp dữ liệu, mất ngữ nghĩa chỉ tiêu hoặc sử dụng danh tính có phạm vi rộng hơn người xem. Vì vậy, câu hỏi cần trả lời không phải chỉ là “công cụ có connector SAP không?”, mà là “đường truy cập này có được hỗ trợ cho đúng đối tượng nguồn, đúng cách tiêu thụ và đúng cách vận hành mà báo cáo cần không?”.

Trong chương **Excel và BI ngoài SAP** của module **SAP Data Analytics**, bài này xây dựng bộ bằng chứng để chọn hoặc loại một giao diện trước khi thiết kế báo cáo. Trọng tâm là dữ liệu từ chứng từ SAP qua lớp công bố đến người tiêu thụ; không phải hướng dẫn mở quyền, cài đặt toàn bộ hệ thống hay tìm cách đọc đối tượng nội bộ.

> **Phạm vi thực hành:** Mọi mã công ty, chứng từ, danh tính và kết quả quan sát trong bài đều là dữ liệu tổng hợp. Không có kết nối nào đến SAP, Power BI Service hoặc Microsoft Excel thật được thực hiện trong bài. Các bảng “quan sát giả lập” dùng để luyện quyết định nghiệm thu, không phải biên bản một sản phẩm đã được kiểm thử tương thích.

**Sản phẩm cần bàn giao** là một hồ sơ lựa chọn giao diện: yêu cầu đầu ra, ma trận ứng viên, nguồn bằng chứng, phép thử và kết luận. Hồ sơ phải chỉ ra cả phần chưa biết; ảnh chụp màn hình có dòng “connection successful” không thay thế sản phẩm này.

## 2. Đơn vị cần xác minh là cả đường tiêu thụ

### 2.1. Một câu “kết nối SAP” che giấu nhiều quyết định

Một đường tiêu thụ có thể viết dưới dạng:

```text
Nguồn và phiên bản
  → Đối tượng được công bố và hợp đồng dữ liệu
  → Giao diện phục vụ đối tượng đó
  → Connector/driver của đúng ứng dụng
  → Chế độ đọc và nơi dữ liệu được lưu
  → Danh tính mà nguồn thực sự nhận
  → Nơi chạy: máy tác giả, gateway, dịch vụ hoặc máy người xem
```

Ví dụ, “Power BI đọc HANA” chưa cho biết đối tượng là calculation view được phép tiêu thụ, view công bố của Datasphere hay cơ sở dữ liệu bên dưới BW. Ba mô tả có thể cùng nhắc đến HANA nhưng không tạo ra cùng một hợp đồng dữ liệu.

**Đối tượng nguồn** là đối tượng mà báo cáo được phép đọc và dựa vào: một BW query, một analytic model, một exposed view hoặc một entity của API. **Giao diện** là cách nguồn phục vụ đối tượng đó: chẳng hạn SQL qua ODBC, dịch vụ OData hoặc giao diện mà connector BW sử dụng. **Connector** là phần ở phía công cụ tiêu thụ biết gọi giao diện. **Driver** là thành phần phụ trợ cần thiết trong một số đường kết nối. Không dùng bốn từ này như từ đồng nghĩa.

### 2.2. Bảy trục phải khớp

| Trục xác minh | Ví dụ mô tả đủ để kiểm | Cách mô tả chưa đủ |
|---|---|---|
| Nguồn | Sản phẩm, edition, release/SPS và môi trường thử đã được chủ nguồn xác nhận | “SAP production” |
| Đối tượng | Tên kỹ thuật được cung cấp, loại đối tượng, grain, phiên bản và trạng thái công bố | “Bảng doanh thu” |
| Giao diện | Giao diện được tài liệu nguồn cho phép đối với loại đối tượng đó | “Có endpoint” |
| Công cụ | Sản phẩm, hệ điều hành, bản phát hành, connector implementation, driver | “Office mới” |
| Chế độ | Import, DirectQuery hoặc live theo đúng nghĩa của công cụ được dùng | “Dữ liệu luôn realtime” |
| Danh tính | Ai đăng nhập công cụ, ai chạy refresh, ai được nguồn nhận diện, phạm vi được phép | “Có SSO” |
| Nơi chạy | Desktop, dịch vụ và gateway cụ thể trong thiết kế được phê duyệt | “Máy tôi chạy được” |

Đây là mẫu phân tích của bài học, không phải ma trận chứng nhận do SAP hay Microsoft ban hành. Khi một trục chưa được xác minh, kết luận cần giữ điều kiện đó; không suy ra phần thiếu từ một cấu hình gần giống.

### 2.3. Tách bốn lớp kết luận

| Lớp | Điều được chứng minh | Điều chưa được chứng minh |
|---|---|---|
| Tài liệu | Hai phía có mô tả đường truy cập cho loại nguồn/đối tượng/chế độ đang xét | Tenant cụ thể đã cấu hình đúng |
| Kỹ thuật | Phép thử được phép đọc đúng đối tượng ở đúng nơi chạy | Chỉ tiêu và quyền đã tương đương |
| Dữ liệu và ngữ nghĩa | Khóa, số tiền, bộ lọc, biến, đơn vị và cách tính đạt tiêu chí đã chốt | Mọi tải và tình huống vận hành đều đạt |
| Vận hành | Refresh, hết hạn đăng nhập, đổi schema và lỗi kết nối được xử lý theo yêu cầu | Quyền sử dụng hoặc phạm vi ngoài hồ sơ được tự động chấp thuận |

Giấy phép, subscription và điều khoản sử dụng cần được người phụ trách xác nhận riêng khi có liên quan. Bài này không diễn giải điều khoản thương mại và không coi cài được driver là bằng chứng có quyền sử dụng dữ liệu.

## 3. Xác định đúng lớp SAP trước khi chọn connector

### 3.1. BW query không đồng nghĩa với bảng trong HANA

Khi báo cáo yêu cầu tái sử dụng một BW query, hãy bắt đầu từ query và giao diện tiêu thụ mà nguồn/công cụ công bố cho nó. Tên máy cơ sở dữ liệu BW chạy trên không tự xác nhận rằng đọc SQL trực tiếp sẽ tái sử dụng các biến, giới hạn, phép tính và cách tổng hợp của query.

Microsoft mô tả connector **SAP BW Application Server** có Import và DirectQuery cho Power BI semantic models; kết nối mới dùng Implementation 2.0, với prerequisite SAP .NET Connector và các điều kiện phiên bản được liệt kê trong tài liệu. Cần đọc đúng trang connector cho trường hợp Application Server hoặc Message Server, thay vì chuyển hướng kết nối chỉ vì hai đường có tên gần nhau. [Nguồn: Microsoft Learn, SAP BW Application Server](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/application-setup-and-connect).

Một điểm đặc biệt cần nghiệm thu là **khác biệt giữa giao diện trả dữ liệu và cách công cụ SAP trình bày**. Tài liệu implementation của Microsoft mô tả connector BW sử dụng MDX, làm phẳng kết quả, đồng thời nêu những khác biệt như local calculations, default filters và một số thuộc tính trình bày. Vì thế, không dùng một ô số trên công cụ SAP làm chuẩn duy nhất khi chưa chốt cùng phạm vi và ý nghĩa. [Nguồn: Microsoft Learn, Implementation details](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/implementation-details).

Trong hồ sơ, ghi riêng “query đã được hỗ trợ qua connector” và “các tính năng query mà báo cáo cần đã được đối chiếu”. Nếu yêu cầu không được giao diện đáp ứng, đó là vấn đề thiết kế cần quyết định, không phải lý do đọc lén đối tượng tầng dưới.

### 3.2. HANA SQL là một đường khác với giao diện BW

Với một nguồn HANA được chủ nguồn cho phép đọc, cần xác nhận đúng view, schema, ngữ cảnh tham số, quyền và phiên bản. Không dùng việc nguồn là HANA để suy ra mọi đối tượng của sản phẩm chạy trên HANA đều là đối tượng SQL được hỗ trợ cho báo cáo ngoài.

Tài liệu connector **SAP HANA database** của Microsoft nêu prerequisite HANA ODBC driver; Power BI Desktop có Import/DirectQuery, còn đường Excel được mô tả là Import. Trang cũng tách điều kiện Excel cho Windows và kiến trúc driver phù hợp. Đây là lý do phải ghi rõ ứng dụng và nền tảng, không chuyển nguyên tuyên bố của Power BI sang mọi bản Excel. [Nguồn: Microsoft Learn, SAP HANA database](https://learn.microsoft.com/en-us/power-query/connectors/sap-hana/overview).

Không suy ra rằng DirectQuery tự bảo toàn một semantic model khác, tự truyền danh tính người xem hoặc tự làm số liệu bằng một BW query. Ba điều đó phải có bằng chứng của đúng đường tiêu thụ, không chỉ có bằng chứng giao thức SQL chạy được.

### 3.3. Datasphere: exposed view và analytic model không thay nhau

Với SAP Datasphere, cần phân biệt rõ lớp bảng/view và lớp mô hình phân tích. Bảng công bố đối tượng của SAP mô tả analytic models có các đường tiêu thụ khác với views; việc một fact view nằm dưới analytic model không làm hai đối tượng tương đương. [Nguồn: SAP Help, Exposing Data For Consumption](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/40ec77ec24f244279a81448969a7e769.html).

Các đường cần kiểm tra theo đúng đối tượng gồm:

- **Exposed view qua SQL:** SAP mô tả tiêu thụ views bằng ODBC/JDBC qua database user/Open SQL schema, kèm điều kiện truy cập và HANA Client. Đó không phải cam kết rằng mọi artifact trong space đều đọc được bằng SQL. [Nguồn: SAP Help, ODBC/JDBC consumption](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/4db6f5a329af44509ae422ad707877b2.html?locale=en-US).
- **Dữ liệu qua OData:** SAP mô tả API cho views và analytic models, với yêu cầu client có khả năng truy cập dịch vụ và xác thực OAuth tương ứng. Chọn đúng loại API, thao tác, tham số và giới hạn, không coi mọi URL OData là cùng ngữ nghĩa. [Nguồn: SAP Help, Consuming Data via the OData API](https://help.sap.com/docs/SAP_DATASPHERE/43509d67b8b84e66a30851e832f66911/7a453609c8694b029493e7d87e0de60a.html).
- **Excel qua SAP add-in:** SAP mô tả đường live từ SAP Analytics Cloud đến Datasphere, tiêu thụ analytic models/perspectives bằng **SAP Analytics Cloud, add-in for Microsoft Excel**. Tên add-in là một phần của yêu cầu, không phải mọi tiện ích “SAP cho Excel” đều thay thế nhau. [Nguồn: SAP Help, Consume Data in Microsoft Excel via an SAP Add-In](https://help.sap.com/docs/SAP_DATASPHERE/43509d67b8b84e66a30851e832f66911/ef6e226fc32e48a5b3655fdb1102c0d5.html).

Không chọn internal view của analytic model làm hợp đồng SQL lâu dài. Phần công khai của [SAP KBA 3674874](https://userapps.support.sap.com/sap/support/knowledge/en/3674874) đã đọc giải thích: truy cập các internal view này qua Open SQL/ODBC/JDBC không phải mục đích thiết kế; truy cập từng có do lỗi và có thể mất sau triển khai lại. Các artifact đó không biểu diễn đầy đủ analytic model. Vì vậy, chọn giao diện tiêu thụ đúng loại đối tượng và kiểm lại hợp đồng, không xin quyền rộng hơn để bám vào internal view. Nội dung công khai này không phải kết quả kiểm thử tenant của bài.

### 3.4. CDS trong S/4HANA không tự là một API bên ngoài

CDS là một phần của mô hình; phải xác định chính xác dịch vụ hoặc giao diện đã được cung cấp cho bên tiêu thụ. Một view xuất hiện trong công cụ phát triển chưa đủ chứng minh nó có hợp đồng phát hành thích hợp, được công bố ra ngoài và được phép dùng cho báo cáo đang thiết kế.

SAP Business Accelerator Hub và tài liệu API tương ứng là điểm xuất phát để tra các API công khai theo đúng sản phẩm. Với custom CDS trong phạm vi phù hợp, SAP có tài liệu riêng về việc công bố thành external OData API. Không áp dụng mặc định quy trình của Cloud Public Edition sang mọi edition hoặc mọi release. [Nguồn: SAP Help, APIs on SAP Business Accelerator Hub](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2628c891a3a04f05a293c7ca5d23e4b6/1e60f14bdc224c2c975c8fa8bcfd7f3f.html), [External API: Exposing a Custom CDS View as OData API](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/f4dcfd6e14b54177b98d6099ddb2014e.html).

Bài này không yêu cầu tự tạo hoặc kích hoạt dịch vụ. Nếu chủ nguồn chưa cung cấp đối tượng được công bố và phạm vi đọc được phép, ghi “chưa có hợp đồng nguồn” rồi dừng lựa chọn kỹ thuật tại đó.

## 4. Đọc tài liệu hai phía theo một hồ sơ có thể kiểm lại

### 4.1. Thứ tự tra cứu

1. **Chốt yêu cầu nghiệp vụ:** báo cáo cần chi tiết chứng từ hay số đã tính trong mô hình, xem tương tác hay ảnh chụp định kỳ, có giữ biến và hierarchy không.
2. **Tra SAP theo đối tượng:** giao diện nào được tài liệu nguồn mô tả cho chính đối tượng đó; điều kiện công bố, quyền và phiên bản là gì.
3. **Tra công cụ tiêu thụ:** connector có trên sản phẩm và nền tảng đang dùng không; chế độ, authentication và hạn chế nào liên quan.
4. **Tra đường triển khai:** cùng đường đó có chạy được ở nơi refresh/xem báo cáo không; driver và danh tính tại điểm đó là gì.
5. **Đối chiếu điều kiện:** tìm giao của hai phía, không chọn danh sách tính năng dài hơn để phủ phần phía kia chưa hỗ trợ.
6. **Thiết kế phép thử:** dùng mẫu tổng hợp và phạm vi được phê duyệt để kiểm các điều kiện còn phụ thuộc cấu hình thực tế.

Không cần đọc toàn bộ tài liệu sản phẩm. Mỗi bằng chứng phải trả lời được một câu hỏi trong hồ sơ. Khi tài liệu không nói tới tổ hợp đang cần, ghi “chưa xác minh” và nêu câu hỏi cần chủ nguồn/nhà cung cấp trả lời; không biến im lặng thành hỗ trợ.

### 4.2. Một dòng bằng chứng phải gắn với mệnh đề cụ thể

| Trường hồ sơ | Nội dung cần lưu | Lỗi cần tránh |
|---|---|---|
| Mã quyết định | Ví dụ IF-001, ứng viên A | Chỉ lưu link không biết phục vụ quyết định nào |
| Mệnh đề | “Loại view X được công bố cho giao diện Y” | “SAP tích hợp tốt” |
| Nguồn | Tiêu đề, URL tài liệu chính thức, mục liên quan | Trang tìm kiếm hoặc lời quảng cáo làm bằng chứng chính |
| Phạm vi | Sản phẩm, edition/release, host và chế độ được nhắc tới | Bỏ selector phiên bản |
| Ngày kiểm | Ngày người rà soát đọc và đối chiếu | Nhầm ngày crawl với ngày kiểm tenant |
| Điều kiện | Driver, exposure, identity và hạn chế liên quan | Chép mỗi dòng “supported” |
| Kết luận | Xác minh được gì, còn chờ gì | Gọi toàn tuyến “PASS” chỉ từ một nguồn |

Trong bài, tài liệu được tra cứu ngày **17/12/2026**. Đây là mốc của hồ sơ bài học, không phải cam kết tất cả nguồn SAP và công cụ BI sẽ giữ nguyên khả năng tại những ngày sau. Khi thực hiện thật, kiểm lại tài liệu và release thực tế thay vì chỉ tái sử dụng kết luận trong bài.

Một giới hạn của tài liệu SAP Help là trang tương tác có thể không hiện toàn bộ nội dung qua chế độ đọc văn bản. Khi đó dùng đúng tài liệu PDF hoặc bản tài liệu chính thức tương ứng để đối chiếu; không suy ra rằng trang trống nghĩa là tính năng không còn tồn tại. Nếu chỉ thấy preview của KBA, giữ giới hạn đó trong ghi chú bằng chứng.

### 4.3. Ba trạng thái không được gộp

- **Đã có căn cứ hỗ trợ:** tài liệu hai phía mô tả tổ hợp liên quan, các điều kiện được ghi đủ; chưa có nghĩa đã thử tenant.
- **Chưa xác minh:** thiếu tài liệu, thiếu phiên bản hoặc chưa chốt danh tính/host; phải nêu rõ thiếu gì.
- **Không chọn cho yêu cầu này:** đối tượng/chế độ không phù hợp hoặc bằng chứng đã cho thấy đường đó không đáp ứng hợp đồng. Không biến kết luận cục bộ thành “công cụ này không hỗ trợ SAP”.

Nếu một tài liệu cũ và tài liệu hiện hành khác nhau, không tự hợp nhất thành cấu hình mới. Ghi khác biệt, ưu tiên tài liệu đúng sản phẩm/phiên bản và chỉ chấp nhận sau khi điều kiện được làm rõ. Một blog có thể giúp hiểu ví dụ, nhưng không tự mở rộng phạm vi hỗ trợ ngoài tài liệu sản phẩm.

## 5. Ma trận năng lực: từ đường kết nối đến yêu cầu báo cáo

### 5.1. Điền theo từng ứng viên, không dùng một cột “SAP”

| Nhóm yêu cầu | Câu hỏi cần trả lời trước khi chấp nhận | Phép thử hoặc bằng chứng |
|---|---|---|
| Đối tượng | Đúng exposed view/query/model nào, có hợp đồng tiêu thụ không? | Tên kỹ thuật do chủ nguồn cung cấp và loại đối tượng |
| Grain | Một dòng đầu ra là dòng chứng từ hay một tổ hợp chiều? | Tập khóa hoặc khóa nhóm đã chốt |
| Measure | Phép tính thực hiện ở nguồn hay ở công cụ? | Công thức và ví dụ có giá trị âm/0 |
| Đơn vị | Tiền giao dịch, tiền công ty hay tiền quy đổi; đơn vị lượng nào? | Giữ currency/unit trong khóa nhóm |
| Biến và bộ lọc | Điều kiện nào bắt buộc, mặc định và do người xem chọn? | Đầu vào cố định, đầu vào thiếu và đầu vào ngoài phạm vi |
| Ngữ nghĩa | Có cần restricted measure, hierarchy, text theo ngôn ngữ không? | Ca phân biệt rõ khi tính năng không đi qua giao diện |
| Danh tính | Nguồn nhận danh tính nào ở mỗi lần đọc? | Hai người dùng mô phỏng có phạm vi khác nhau |
| Dữ liệu lưu lại | Dữ liệu rời nguồn, được cache/import hoặc chia sẻ ở đâu? | Thiết kế lưu trữ và phạm vi người xem được phép |
| Hoàn tất đọc | Có phân trang, giới hạn, timeout hoặc bước tải tiếp không? | Đếm khóa và xác nhận kết thúc toàn bộ kết quả |
| Kiểu dữ liệu | Khóa có số 0 đầu, decimal, ngày và NULL có giữ ý nghĩa không? | Mẫu khóa dạng text và giá trị biên đã công bố |
| Vận hành | Ai refresh, ở host nào, khi đăng nhập/credential hết hạn thì sao? | Kịch bản dịch vụ/gateway được phép, không chỉ Desktop |
| Thay đổi | Schema, version, model hoặc permission đổi thì ai kiểm lại? | Điều kiện vô hiệu hóa biên bản cũ và chủ sở hữu |

Các phép thử trên là tiêu chí thiết kế của bài. Không được suy ngược rằng giao diện không liệt kê một tính năng trong bảng này chắc chắn không hỗ trợ; cần kiểm tài liệu và phép thử cho đúng trường hợp.

### 5.2. Import, DirectQuery và live phải mô tả bằng hành vi

Không dùng một nhãn chế độ thay cho hợp đồng. Với mỗi ứng viên, trả lời:

- Hành động nào gửi yêu cầu tới nguồn và ai thực hiện hành động đó?
- Phần nào là dữ liệu đã lưu tại công cụ, phần nào được đọc lại?
- Thời điểm nguồn dùng để đối chiếu là thời điểm nào?
- Khi người xem đổi bộ lọc, đó là lọc bản sao hay yêu cầu mới tới nguồn?
- Quyền của người xem được áp dụng tại nguồn, tại mô hình tiêu thụ hay cả hai?

Với thiết kế **Import**, phải nghiệm thu bản dữ liệu đã được nạp và quyền truy cập bản đó. Không giả định quyền của từng người xem tại nguồn được tự áp dụng lại lên mọi dòng đã import. Với **DirectQuery/live**, vẫn phải kiểm danh tính, đường truy vấn và các lớp trung gian trong đúng triển khai; nhãn không tự chứng minh nguồn luôn nhận người xem cuối.

Tài liệu SSO/gateway của Microsoft mô tả các lựa chọn và điều kiện theo nguồn, phương thức SSO và chế độ. Khi yêu cầu truyền danh tính, đối chiếu chính tổ hợp trong thiết kế; không lấy “dịch vụ có SSO” làm bằng chứng cho một connector hoặc một refresh cụ thể. [Nguồn: Microsoft Learn, Overview of single sign-on for on-premises data gateways](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-sso-overview).

### 5.3. Quy tắc loại sớm một ứng viên

Loại ứng viên cho yêu cầu hiện tại nếu có căn cứ rõ ràng rằng nó cần một trong các thay đổi sau mà chủ yêu cầu chưa chấp nhận:

1. Thay analytic model/BW query bằng một view khác và tự tái xây logic nhưng vẫn coi là cùng nguồn chuẩn.
2. Bỏ biến bắt buộc, tiền tệ, đơn vị hoặc chiều cần thiết để số liệu nhìn khớp.
3. Dùng danh tính rộng quyền hơn nhằm giải quyết thiếu dữ liệu mà không có hợp đồng bảo vệ ở lớp tiêu thụ.
4. Dựa vào internal object, endpoint không được công bố hoặc workaround không nằm trong phạm vi hỗ trợ đã xác minh.
5. Chỉ chạy ở Desktop trong khi đầu ra bắt buộc có refresh dịch vụ và chưa có đường triển khai được chấp thuận.

“Loại” ở đây là quyết định kiến trúc cho hợp đồng đang xét. Nếu đổi yêu cầu và được chấp thuận, mở một phiên bản hồ sơ mới, không sửa ngầm tiêu chí sau khi đã nhìn thấy kết quả.

## 6. Quy trình kiểm chứng có cổng dừng

```mermaid
flowchart TD
    A["Chốt yêu cầu và mẫu chứng từ được phép"] --> B["Định danh nguồn và đúng đối tượng"]
    B --> C["Tra giao diện nguồn và connector tiêu thụ"]
    C --> D{"Đủ căn cứ cho đúng tổ hợp?"}
    D -->|Chưa| E["Ghi điểm chưa xác minh và chủ sở hữu"]
    D -->|Không phù hợp| F["Loại ứng viên cho hợp đồng hiện tại"]
    D -->|Có| G["Chốt identity, nơi chạy và bản dữ liệu"]
    G --> H["Thử đọc mẫu nhỏ theo phạm vi cho phép"]
    H --> I["So khóa, nhóm, tiền tệ và ngữ nghĩa"]
    I --> J{"Đúng dữ liệu và đúng quyền?"}
    J -->|Không| K["Giữ bằng chứng và dừng chấp nhận"]
    J -->|Có| L["Kiểm đường vận hành cần bàn giao"]
    L --> M["Ghi kết luận có giới hạn và điều kiện kiểm lại"]
```

### 6.1. Cổng A: hợp đồng nguồn

Trước lần đọc đầu tiên, chủ nguồn phải cung cấp hoặc xác nhận đối tượng và phạm vi được phép. Không dò tìm tên bảng/view từ lỗi để mở rộng phạm vi. Người làm báo cáo cần biết grain, khóa hoặc khóa nhóm, trường tiền và đơn vị, kỳ, snapshot cũng như đầu ra kỳ vọng của mẫu.

Nếu hợp đồng là một BW query hay analytic model, ghi rõ những ngữ nghĩa bắt buộc được giữ. Nếu chủ yêu cầu chỉ cần dữ liệu chi tiết và đồng ý nhận exposed view theo hợp đồng khác, ghi quyết định đó; không giả vờ hai lựa chọn tương đương.

### 6.2. Cổng B: tài liệu của cả nguồn và công cụ

Đọc theo đúng tổ hợp đã mô tả ở mục 2. Không dùng một chứng nhận connector để kết luận toàn bộ thiết kế đã được chứng nhận. Không dùng việc một ứng dụng đọc được OData để suy ra nó có sẵn luồng OAuth, refresh và parsing phù hợp cho mọi API OData.

Kết quả qua cổng B là **ứng viên có căn cứ để thử**, không phải một cam kết vận hành. Các điều kiện chưa xác minh ở host dịch vụ cần được ghi thành việc còn chờ, không che trong ghi chú cuối báo cáo.

### 6.3. Cổng C: đọc và đối chiếu dữ liệu mẫu

Ở sandbox được phê duyệt, chỉ đọc đúng đối tượng đã được cung cấp, giới hạn phạm vi theo hợp đồng. Trước khi biến đổi để hiển thị, giữ các cột khóa và các thuộc tính cần đối chiếu. Đối với đầu ra tổng hợp, giữ đầy đủ khóa nhóm thay vì cố tìm một khóa dòng không còn tồn tại.

Kiểm tra hai chiều: khóa nào nguồn có mà kết quả không có, và khóa nào kết quả có mà nguồn không có. Sau đó kiểm số lần xuất hiện và giá trị theo từng khóa. Tổng tiền khớp không chứng minh không mất hoặc nhân dòng; một dòng số 0 bị mất không đổi tổng tiền.

Với API có phân trang, số dòng preview không phải bằng chứng tải đủ. Với query tổng hợp, số nhóm bằng số nhóm kỳ vọng không chứng minh các dòng nguồn được bao phủ đúng. Mỗi loại đầu ra cần phép kiểm tương ứng, theo khả năng truy vết đã được thiết kế và được phép.

### 6.4. Cổng D: đúng danh tính và đường vận hành

Phải phân biệt người mở báo cáo, người/ứng dụng chạy refresh và danh tính nguồn nhận. Không thử bằng tài khoản quản trị để rồi ghi kết luận cho người dùng thông thường. Các phép thử phạm vi chỉ dùng người dùng thử và dữ liệu tổng hợp đã được phép.

Nếu báo cáo sẽ chạy qua gateway, phải kiểm đường đó ở nơi chạy mục tiêu, không chỉ cài driver trên máy tác giả. Microsoft có tài liệu riêng cho data source HANA tại gateway; việc có kết nối Desktop không thay bước xác minh vận hành này. [Nguồn: Microsoft Learn, Manage your data source — SAP HANA](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-enterprise-manage-sap).

Không ghi password, token, client secret hoặc chuỗi kết nối có bí mật vào hồ sơ. Lưu tên tham chiếu cấu hình và người quản lý; bằng chứng chỉ cần đủ để xác định chính xác cấu hình đã được kiểm.

## 7. Sản phẩm mẫu: chọn đường cho báo cáo chứng từ tổng hợp

### 7.1. Hợp đồng dữ liệu học tập

Nhóm phân tích có một tập dữ liệu giả lập `SALES_CTL` tại ảnh chụp **S1**. Tên tập, trường và số chứng từ dưới đây là hợp đồng tự xây cho bài học, không phải tên chuẩn của bảng, CDS hay API SAP.

Các trường chung cho mọi dòng là `SOURCE_ID=SYN`, `CLIENT_ID=100`, `LEDGER_ID=0L`, `FISCAL_YEAR=2026`, `STATUS=POSTED`, `SNAPSHOT=S1`. `FISCAL_PERIOD` là kỳ tài chính đã được cung cấp; không suy ra từ tháng dương lịch. Khóa dòng gồm source, client, ledger, năm, công ty, chứng từ và dòng. Tiền tệ là thuộc tính bắt buộc khi nhóm số tiền.

`AMOUNT` là số tiền giao dịch có dấu, chính xác đến hai chữ số thập phân. Trong fixture này không có quy đổi tiền tệ, không có giá trị thiếu, không có loại bỏ trùng theo số tiền. Hai dòng bằng 100 USD có thể là hai giao dịch hợp lệ nếu khóa khác nhau; việc cùng giá trị không cho phép bỏ một dòng.

| LINE | COMPANY | FISCAL_PERIOD | DOCUMENT | ITEM | CURRENCY | AMOUNT |
|---:|---|---|---|---|---|---:|
| 1 | A100 | 011 | D001 | 001 | USD | 100.00 |
| 2 | A100 | 011 | D001 | 002 | USD | 50.00 |
| 3 | A100 | 011 | D002 | 001 | USD | -20.00 |
| 4 | A100 | 011 | D003 | 001 | EUR | 80.00 |
| 5 | B200 | 011 | D004 | 001 | USD | 200.00 |
| 6 | B200 | 011 | D004 | 002 | USD | -30.00 |
| 7 | B200 | 011 | D005 | 001 | EUR | 40.00 |
| 8 | B200 | 011 | D006 | 001 | USD | 0.00 |
| 9 | A100 | 012 | D007 | 001 | USD | 120.00 |
| 10 | A100 | 012 | D008 | 001 | EUR | 10.00 |
| 11 | B200 | 012 | D009 | 001 | USD | 90.00 |
| 12 | B200 | 012 | D010 | 001 | EUR | -5.00 |

Hai danh tính **mô phỏng**:

- `U_A` chỉ được xem công ty A100.
- `U_AB` được xem A100 và B200.

Đây là ma trận kỳ vọng do đề bài đặt ra. Không có tài khoản thật, lệnh cấp quyền hoặc thay đổi hệ thống nào trong bài. Không suy ra cơ chế bảo vệ đang tồn tại chỉ từ hai tên người dùng này.

### 7.2. Hai yêu cầu báo cáo không được gộp

**Yêu cầu R1 — Chi tiết đối chiếu định kỳ:** Người dùng cần bản chi tiết kỳ 011 ở S1, có đầy đủ khóa dòng, số tiền và currency; chấp nhận ảnh chụp Import theo lịch đã thỏa thuận. Họ không yêu cầu tái sử dụng hierarchy hay measure riêng của analytic model. Phạm vi người xem phải được bảo vệ và nghiệm thu trên bản dữ liệu đã import.

**Yêu cầu R2 — Phân tích theo mô hình đã quản trị:** Người dùng Excel cần tiêu thụ analytic model đã được chủ mô hình phê duyệt, giữ các chiều, biến và chỉ tiêu mà hợp đồng mô hình yêu cầu. Họ không đồng ý thay bằng fact view rồi tự xây lại logic. Trong bài chỉ kiểm số tiền cơ sở của fixture; các tính năng khác cần ca kiểm riêng trước khi chấp nhận R2.

Điểm quyết định là **đối tượng cần giữ**, không phải giao diện nào mở nhanh hơn. R1 có thể xét exposed view theo hợp đồng chi tiết. R2 phải chọn đường tiêu thụ thích hợp cho analytic model; kết quả R1 không thay biên bản nghiệm thu R2.

### 7.3. Ma trận ứng viên đã điền

| Ứng viên | Đường đề xuất | Quyết định trong bài và lý do |
|---|---|---|
| A | Datasphere exposed view → ODBC → Power Query HANA → Excel Import | Giữ để thử R1: loại đối tượng và cách đọc SQL có căn cứ; còn phải xác nhận bản Excel/driver, deployment, identity và quyền trên dữ liệu Import |
| B | Datasphere analytic model → internal SQL view → cùng đường A | Không chọn cho R2: thay đường tiêu thụ và đối tượng; không dựa vào việc đã từng nhìn thấy internal view |
| C | Datasphere analytic model → live connection của SAC → SAP Analytics Cloud, add-in for Microsoft Excel | Giữ để thử R2: đường được SAP mô tả; còn kiểm quyền, phiên bản, subscription, biến, chiều và hành vi mô hình thực tế |
| D | BW query → HANA SQL dưới BW → công cụ BI | Không chấp nhận như đường tương đương query; chưa có bằng chứng giữ hợp đồng query |
| E | BW query → connector BW đúng loại server → Power BI | Là ứng viên riêng nếu có yêu cầu BW; phải mở hồ sơ theo query/phiên bản/chế độ và kiểm các khác biệt ngữ nghĩa |

Ma trận là quyết định cho yêu cầu giả lập, không phải bảo đảm cấu hình A/C/E đã chạy được. Không có phép đo tốc độ để xếp hạng các ứng viên; một đường không giữ hợp đồng không trở thành phù hợp chỉ vì nhanh.

### 7.4. Mốc kiểm soát ở kỳ 011, snapshot S1

| Danh tính | COMPANY | CURRENCY | Số dòng chi tiết | Số chứng từ | Tổng có dấu |
|---|---|---|---:|---:|---:|
| U_A hoặc U_AB | A100 | USD | 3 | 2 | 130.00 |
| U_A hoặc U_AB | A100 | EUR | 1 | 1 | 80.00 |
| U_AB | B200 | USD | 3 | 2 | 170.00 |
| U_AB | B200 | EUR | 1 | 1 | 40.00 |

Với R1, `U_A` có **4 dòng/4 khóa dòng/3 chứng từ**, `U_AB` có **8 dòng/8 khóa dòng/6 chứng từ**. Khóa chứng từ đầy đủ vẫn gồm phạm vi nguồn, client, ledger, công ty và năm; các mã trong fixture không phải bằng chứng rằng chỉ `DOCUMENT` luôn duy nhất trong hệ thống thật.

Với đầu ra phân tích chỉ nhóm theo COMPANY/CURRENCY, kỳ và năm đã cố định, `U_A` có **2 nhóm**, `U_AB` có **4 nhóm**. Không đòi analytic model trả 8 dòng chi tiết nếu query đã tổng hợp thành 4 nhóm. Ngược lại, không tuyên bố đã kiểm đủ 8 khóa chỉ vì 4 tổng nhóm khớp.

Không tạo tổng chung “420” bằng `130 + 80 + 170 + 40`, vì phép cộng đó trộn USD và EUR. Có thể cộng cùng USD qua hai công ty nếu đúng yêu cầu và cùng ý nghĩa đại lượng, nhưng bằng chứng theo từng công ty vẫn cần giữ để phát hiện lệch phạm vi.

### 7.5. Kiểm nhanh số học bằng mã không kết nối hệ thống

Đoạn JavaScript sau chỉ dùng hằng số trong bộ nhớ, không đọc file, không gọi API và không dùng SAP runtime. Đơn vị tính nội bộ là **cent của chính currency từng dòng**. Nó kiểm fixture và tạo mốc đối chiếu cho bài; không kiểm một connector hoặc hệ thống phân quyền thật.

```javascript
const rows = [
  ['A100','011','D001','001','USD', 10000],
  ['A100','011','D001','002','USD',  5000],
  ['A100','011','D002','001','USD', -2000],
  ['A100','011','D003','001','EUR',  8000],
  ['B200','011','D004','001','USD', 20000],
  ['B200','011','D004','002','USD', -3000],
  ['B200','011','D005','001','EUR',  4000],
  ['B200','011','D006','001','USD',     0],
  ['A100','012','D007','001','USD', 12000],
  ['A100','012','D008','001','EUR',  1000],
  ['B200','012','D009','001','USD',  9000],
  ['B200','012','D010','001','EUR',  -500]
];
const users = { U_A: ['A100'], U_AB: ['A100','B200'] };
const encode = parts => JSON.stringify(parts);
const lineKey = r => encode(['SYN','100','0L','2026',r[0],r[2],r[3]]);
const docKey = r => encode(['SYN','100','0L','2026',r[0],r[2]]);
function controls(user) {
  const permitted = users[user];
  if (!permitted) throw new Error('Unknown simulated user');
  const selected = rows.filter(r => r[1] === '011' && permitted.includes(r[0]));
  const groups = new Map();
  for (const r of selected) {
    const k = encode([r[0],r[4]]);
    const g = groups.get(k) || { company:r[0], currency:r[4], lines:0, cents:0 };
    g.lines += 1;
    g.cents += r[5];
    groups.set(k,g);
  }
  return {
    user, lines:selected.length,
    uniqueLineKeys:new Set(selected.map(lineKey)).size,
    documents:new Set(selected.map(docKey)).size,
    groups:[...groups.values()]
  };
}
console.log(JSON.stringify([controls('U_A'),controls('U_AB')],null,2));
```

Kết quả kỳ vọng rút gọn:

```text
U_A:  lines=4, uniqueLineKeys=4, documents=3
      A100/USD: lines=3, cents=13000
      A100/EUR: lines=1, cents=8000
U_AB: lines=8, uniqueLineKeys=8, documents=6
      A100/USD: lines=3, cents=13000
      A100/EUR: lines=1, cents=8000
      B200/USD: lines=3, cents=17000
      B200/EUR: lines=1, cents=4000
```

Hàm `controls` áp ma trận mô phỏng trong bộ nhớ nhằm tính đáp án. Nó **không phải cơ chế authorization** để triển khai cho dữ liệu thật. Trong hệ thống thực, nguồn và lớp tiêu thụ phải thực thi kiểm soát truy cập theo thiết kế được phê duyệt; không bảo vệ dữ liệu chỉ bằng một bộ lọc JavaScript tại máy người xem.

## 8. Đọc quan sát giả lập và quyết định đúng cổng

Các ca dưới đây **độc lập**, mỗi ca bắt đầu từ S1 gốc, kỳ 011 và đúng danh tính được nêu. Không cộng dồn thay đổi giữa các ca.

### 8.1. Kết nối mở nhưng không thấy đối tượng được yêu cầu

**Quan sát giả lập:** A mở được kết nối SQL bằng database user đã được cấp, nhưng đối tượng exposed view do chủ nguồn chỉ định không hiện trong phạm vi đã được cho phép.

**Chưa được kết luận:** “Excel không hỗ trợ Datasphere”, “cần quyền quản trị” hoặc “hãy đoán tên physical view”. Việc mở được session chỉ cho biết một phần tuyến hoạt động.

**Xử lý hồ sơ:** ghi đúng tên đối tượng đã được cung cấp, loại đối tượng, môi trường, thời điểm và mã lỗi đã loại bí mật. Đề nghị chủ nguồn xác nhận trạng thái công bố và phạm vi quyền của danh tính thử. Chưa đọc được mẫu thì Cổng C chưa đạt. Nếu đối tượng thực sự là analytic model nhưng thiết kế A chỉ dành cho exposed view, quay lại cổng chọn giao diện thay vì tiếp tục thử quyền.

### 8.2. Đã nhận trang đầu nhưng không phải toàn bộ dữ liệu

**Quan sát giả lập:** Một ứng viên API cho R1 nhận kết quả theo các trang 3/3/2 dòng; công cụ mới xử lý trang đầu, chứa LINE 1–3. Người thử thấy A100/USD = 130.00 rồi đánh dấu đạt.

**Đối chiếu:** Trang đầu có 3 dòng/2 chứng từ, thiếu LINE 4–8. Tổng USD của A100 đúng nhưng thiếu A100/EUR, B200/USD, B200/EUR và cả dòng số 0 D006. Dữ liệu kỳ 011 của `U_AB` phải đủ 8 khóa, không phải 3.

**Quyết định:** Chưa đạt tính đầy đủ. Kiểm cơ chế phân trang và kết thúc kết quả theo tài liệu của chính API/connector, sau đó chạy lại toàn bộ phép kiểm. Không đoán rằng cứ đủ một trang nhỏ thì tổng đã đại diện toàn bộ kết quả. Trang 3/3/2 là thiết kế thử, không phải giới hạn trang của sản phẩm SAP nào.

### 8.3. Có đủ khóa nhưng một dòng xuất hiện hai lần

**Quan sát giả lập:** Kết quả R1 của `U_AB` có 9 dòng, 8 khóa phân biệt. LINE 1 xuất hiện hai lần; các dòng khác đúng. A100/USD hiển thị 230.00 thay vì 130.00.

**Quyết định:** Không đạt bảo toàn grain. Truy vết bước nào tạo bản sao trên chính bộ mẫu, chẳng hạn hợp nhất hai phần tải có giao nhau hoặc phép ghép làm giàu. Không dùng `SUM(DISTINCT AMOUNT)` hay xóa dòng theo số tiền; phải xác định bản sao theo khóa và hợp đồng tải.

Ngay cả khi tổng ròng tình cờ khớp do các bản sao âm/dương bù nhau, tiêu chí số lần xuất hiện vẫn không đạt. Trường hợp này không chứng minh giao thức sai; nó chứng minh kết quả tuyến đang kiểm chưa đáp ứng hợp đồng.

### 8.4. Thiếu bộ lọc kỳ nhưng số trông hợp lý

**Quan sát giả lập:** Kết quả R1 đọc cả 12 dòng S1 thay vì kỳ 011. Công cụ trả bốn nhóm khi bỏ kỳ khỏi biểu diễn.

| COMPANY | CURRENCY | Tổng sai do trộn kỳ 011 và 012 | Tổng đúng kỳ 011 |
|---|---|---:|---:|
| A100 | USD | 250.00 | 130.00 |
| A100 | EUR | 90.00 | 80.00 |
| B200 | USD | 260.00 | 170.00 |
| B200 | EUR | 35.00 | 40.00 |

Số nhóm vẫn bằng 4 nhưng tập dữ liệu khác. Phải chứng minh bộ lọc/biến được áp dụng đúng trong đường tiêu thụ, không chỉ xuất hiện trên một ô nhập. Nếu một mặc định của công cụ SAP không đi qua giao diện, điều kiện cần được biểu diễn và nghiệm thu theo thiết kế được chấp thuận.

### 8.5. Refresh bằng danh tính khác người xem

**Quan sát giả lập:** Workbook R1 dự định dành cho `U_A`, nhưng bản Import được tạo từ phạm vi `U_AB`. Khi người xem mở workbook, dữ liệu B200 vẫn nằm trong bản đã nạp.

**Quyết định:** Không chấp nhận chia sẻ bản đó cho đối tượng chỉ được xem A100. Dừng bàn giao, giữ bằng chứng đã loại dữ liệu nhạy cảm và yêu cầu xử lý phạm vi trên bản dữ liệu tiêu thụ theo thiết kế được duyệt. Một slicer COMPANY=A100 không phải bằng chứng dữ liệu B200 đã được bảo vệ.

Bài không đặt quy tắc rằng mọi Import đều không an toàn; vấn đề là hợp đồng quyền chưa được thực thi và kiểm chứng ở nơi dữ liệu đã sao chép. Cũng không kết luận mọi DirectQuery/live đều an toàn hơn khi chưa kiểm danh tính và chính sách thực tế.

### 8.6. Desktop đạt, đường dịch vụ chưa đạt

**Quan sát giả lập:** Một báo cáo Power BI dùng nguồn HANA đọc đúng mẫu trên Desktop. Hồ sơ triển khai yêu cầu refresh từ dịch vụ qua gateway, nhưng driver/cấu hình tại host mục tiêu chưa được xác minh; chưa có log thử đường đó.

**Quyết định:** Ghi “Desktop data test đạt trên mẫu; vận hành dịch vụ chưa kiểm”. Không ghi toàn bộ tuyến đạt, cũng không ghi connector không hỗ trợ. Chuyển yêu cầu cấu hình host cho chủ vận hành theo tài liệu và phạm vi được phép; không tự thay credential hay nới mạng.

Điểm quan trọng là có **hai bằng chứng triển khai khác nhau**. Đổi host hoặc đổi danh tính làm mất căn cứ dùng một kết quả Desktop để bảo đảm lần chạy khác.

### 8.7. So khác snapshot tạo ra chênh lệch giả

**Quan sát giả lập:** Ở S2, fixture có thêm một dòng điều chỉnh `A100/011/D011/001/USD/-5.00`, các trường chung giống S1 và snapshot là S2. Bản Import vẫn là S1 nhưng người kiểm so với nguồn S2.

Tại S2 kỳ 011, `U_AB` có 9 dòng/9 khóa/7 chứng từ; A100/USD là 125.00. Chênh -5.00 so với S1 không chứng minh connector làm mất dữ liệu. Phải so cùng snapshot hoặc dùng bridge thay đổi đã được chủ dữ liệu xác nhận.

Đây là bổ sung một dòng tổng hợp độc lập, không phải hướng dẫn sửa chứng từ đã ghi sổ. Không đổi cận dung sai để “chấp nhận” sai khác thời điểm; ghi rõ mốc dữ liệu và điều kiện refresh trước khi kết luận.

## 9. Hồ sơ lựa chọn giao diện mẫu

### 9.1. Phiếu IF-001 cho yêu cầu chi tiết

| Mục | Giá trị đã điền cho tình huống học tập |
|---|---|
| Mục đích | R1: chi tiết kỳ 011, năm 2026, snapshot S1, có truy vết theo khóa |
| Đối tượng nguồn | Exposed view được chủ nguồn giả lập cung cấp theo hợp đồng SALES_CTL; không phải analytic model |
| Ứng viên giữ lại | A: SQL consumption cho exposed view, Excel Power Query HANA Import |
| Căn cứ sản phẩm | SAP có tài liệu view consumption qua ODBC/JDBC; Microsoft có tài liệu HANA connector cho Excel với điều kiện nền tảng/driver |
| Hợp đồng số liệu | 8 dòng/8 khóa/6 chứng từ cho U_AB; 4 dòng/4 khóa/3 chứng từ cho U_A; các tổng ở mục 7.4 |
| Hợp đồng quyền | Nguồn phải nhận danh tính được phê duyệt; bản Import và audience phải có kiểm soát phù hợp, không dùng slicer thay bảo vệ |
| Bằng chứng hiện có | Tài liệu chính thức đã tra và fixture có mốc số học; chưa có runtime log |
| Chưa xác minh | Tenant/release thực tế, phiên bản Excel/driver, trạng thái exposure, identity, nơi refresh, chính sách lưu và chia sẻ |
| Kết luận | Có căn cứ để đưa A vào thử nghiệm R1; **chưa chấp nhận vận hành hoặc chia sẻ** |
| Điều kiện kiểm lại | Đổi object/version/driver/identity/host/mode/schema hoặc hợp đồng quyền, snapshot, chỉ tiêu |

Bốn quyết định thiết kế cần giải thích được:

1. **Chọn theo grain của R1:** dùng exposed view có đủ khóa vì mục tiêu là truy vết chứng từ, không giả định một kết quả tổng hợp có thể chứng minh đủ dòng nguồn.
2. **Giữ currency cùng measure:** hai tổng khác tiền không được cộng thành một số. Việc giữ trường đơn vị là điều kiện đối chiếu, không phải tùy chọn trình bày.
3. **Kiểm bản Import như một bản dữ liệu có audience riêng:** phạm vi nguồn đúng tại lần đọc chưa bảo đảm mọi người nhận workbook đều được phép xem mọi dòng đã lưu.
4. **Để phần runtime ở trạng thái chưa kiểm:** một bộ fixture tự tính không phải bằng chứng phần mềm đã tải đúng, nên không gắn nhãn PASS cho tenant hoặc gateway chưa dùng.

**Nhánh ngoại lệ:** Nếu exposed view không có grain/khóa như R1 cần, dừng chọn A cho hợp đồng này và nhờ chủ nguồn cung cấp một sản phẩm dữ liệu phù hợp. Không tự đổi yêu cầu thành “chỉ cần tổng”, không mở đối tượng nội bộ hoặc quyền rộng để lấy thêm dữ liệu.

### 9.2. Phiếu IF-002 cho yêu cầu mô hình

Với R2, ghi đối tượng là analytic model được quản trị và ứng viên C. Các ca kiểm ít nhất phải bao phủ một biến có tác động thực sự, một lựa chọn chiều, một chỉ tiêu đặc thù của mô hình, cùng hai phạm vi người dùng được phép. Các phép so phải có cùng filter, snapshot và định nghĩa chỉ tiêu.

Mốc COMPANY/CURRENCY ở mục 7.4 chỉ chứng minh được một phần của yêu cầu. Nếu hợp đồng mô hình còn có hierarchy hoặc measure riêng, phải bổ sung dữ kiện của chủ mô hình và kết quả kỳ vọng trước khi kết luận. Không bịa công thức hoặc dữ liệu còn thiếu để hoàn thiện biên bản.

Hồ sơ mẫu kết luận: **C có căn cứ tài liệu để thử, B bị loại khỏi yêu cầu R2; chưa có cấu hình hay kiểm thử sản phẩm thật để chấp nhận C.** Nếu người dùng sau đó đồng ý nhận view và tự quản trị công thức ở Excel, đó là yêu cầu mới, không phải cách sửa kết quả R2 đã không đạt.

### 9.3. Biên bản phải tách kỳ vọng khỏi quan sát

Một dòng test nên có các trường sau:

```text
Test ID: R1-DATA-01
Cấu hình: ứng viên A, reference cấu hình đã được phê duyệt
Đối tượng: đúng exposed view trong hồ sơ, không internal view
Phạm vi: năm 2026, kỳ 011, S1, POSTED, tiền giao dịch
Identity nguồn kỳ vọng: danh tính thử U_A theo ma trận mô phỏng
Kỳ vọng: 4 dòng, 4 khóa, 3 chứng từ; A100/USD=130.00, A100/EUR=80.00
Quan sát thực tế: CHƯA CHẠY TRÊN HỆ THỐNG
Sai khác: chưa đánh giá
Kết luận: chưa kiểm runtime; không gọi PASS
Người/phạm vi xác nhận: điền khi thực hiện thật theo quyền được giao
```

Đối với quan sát giả lập ở mục 8, có thể điền số liệu đề bài vào cột “quan sát giả lập”, nhưng không bỏ chữ giả lập. Đối với một phiên chạy thực tế, ghi mốc hoàn tất, tham số thực sự đã gửi và bằng chứng được phép lưu; không chỉ ghi ngày mở workbook.

### 9.4. Tiêu chí nghiệm thu có thể kiểm lại

Các dòng sau hoàn thiện hồ sơ IF-001/IF-002 bằng điều kiện đầu vào, phép kiểm và quyết định cụ thể. Đây là **kỳ vọng cho bài học**, không phải các test đã chạy trên connector:

| Điều kiện đã chốt (Given) | Phép kiểm (When) | Kết quả bắt buộc và quyết định (Then) |
|---|---|---|
| R1, S1, kỳ 011, danh tính nguồn U_A và audience chỉ A100 | Đối chiếu khóa hai chiều, số lần xuất hiện và tiền theo currency trên bản Import | Đúng LINE 1–4, 4 dòng/4 khóa/3 chứng từ; USD 130, EUR 80; không có khóa B200. Chỉ chấp nhận phần dữ liệu sau khi có bằng chứng thực, không suy ra vận hành đã đạt |
| R1, U_AB, API giả lập chia 3/3/2 dòng | Chỉ nhận LINE 1–3 rồi so hợp đồng hoàn tất đọc | Chưa đạt: thiếu LINE 4–8 dù A100/USD vẫn 130; phải đọc đủ và kiểm lại 8 khóa trước kết luận |
| R1, bản Import chứa LINE 1–8 nhưng audience chỉ A100 | Kiểm phạm vi dữ liệu đã lưu, không chỉ slicer mặc định | Dừng chia sẻ vì có dữ liệu B200 chưa được audience cho phép; chuyển người phụ trách xử lý theo thiết kế quyền, không mở thêm quyền |
| R2 yêu cầu analytic model, không đồng ý thay bằng fact view | So ứng viên B/C với đối tượng được yêu cầu và nguồn bằng chứng | Loại B khỏi R2; C mới đủ căn cứ để thử. Chưa chấp nhận C khi còn thiếu ca biến/chiều/measure và phép kiểm danh tính, không dùng mốc bốn tổng thay toàn bộ ngữ nghĩa mô hình |

Ngoại lệ ở mục 9.1 và các quan sát mục 8 phải được giữ trong hồ sơ. Khi đổi đối tượng, phiên bản, mode, identity hoặc host, mở lại các cổng bị ảnh hưởng; không tái dùng kết luận cũ cho một đường tiêu thụ khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thấy tên SAP trong danh sách connector rồi chốt thiết kế | Chưa xác định nguồn, object, mode và host; dễ chấp nhận nhầm một tổ hợp không được mô tả | Điền đủ bảy trục trước khi chọn ứng viên |
| Đồng nhất HANA, BW và Datasphere | Dựa vào công nghệ nền thay hợp đồng; có thể bỏ biến, phép tính hoặc lớp kiểm soát của đối tượng chuẩn | Bắt đầu từ đối tượng nghiệp vụ được công bố |
| Internal view đọc được nên coi là giao diện ổn định | Nhầm khả năng truy cập với hỗ trợ; đối tượng nội bộ có thể đổi hoặc biến mất sau triển khai lại | Dùng interface đúng loại artifact và bằng chứng nguồn |
| Đổi BW query/analytic model thành bảng mà không đổi hồ sơ | Làm mất nguồn chuẩn, biến và logic đang được yêu cầu | Xin quyết định đổi hợp đồng và mở hồ sơ phiên bản mới |
| Dùng một tuyên bố của Power BI cho mọi Excel | Khác sản phẩm, nền tảng, mode và prerequisite; có thể chọn chế độ không tồn tại trên host cần dùng | Tra connector ở đúng host và bản ứng dụng |
| Kết luận mọi OData có cách xác thực/refresh giống nhau | Giao thức chung không bảo đảm authentication và deployment; client có thể đọc thử nhưng không refresh được theo yêu cầu | Kiểm API và client theo đúng tổ hợp, không tự đoán flow |
| “Có SSO” nghĩa là nguồn luôn nhận người xem | Refresh và viewer có thể đi qua identity khác nhau; bản dữ liệu có thể rộng hơn phạm vi người nhận | Ghi và kiểm danh tính ở mỗi lần nguồn được gọi |
| Preview đúng nghĩa là tải đầy đủ | Có thể mới nhận một trang hoặc tập mẫu | Kiểm kết thúc đọc, khóa và nhóm theo hợp đồng |
| Tổng bằng nhau nghĩa là tuyến đúng | Dòng số 0 có thể mất, âm/dương có thể bù nhau | So khóa hai chiều, số lần xuất hiện và tiền theo nhóm |
| Sửa filter/currency để làm tổng khớp | Đổi điều kiện sau quan sát, không kiểm thiết kế ban đầu | Chốt điều kiện trước thử và ghi mọi thay đổi |
| Desktop đạt nên cam kết refresh dịch vụ | Host, driver và credential có thể khác; lần refresh dịch vụ có thể không chạy hoặc dùng phạm vi khác | Thử đúng đường vận hành hoặc giữ rõ trạng thái chưa kiểm |
| Chép thông tin bí mật vào bằng chứng | Hồ sơ trở thành nơi phát tán credential | Lưu reference cấu hình, che bí mật và hạn chế audience |

## Bài thực hành

Mỗi bài độc lập, dùng snapshot S1 và kỳ 011 nếu không nêu khác. Không cần kết nối SAP thật để làm các bài này.

### Bài 1. Viết lại một yêu cầu mơ hồ

Nhóm gửi yêu cầu: “Dùng Excel mới nhất nối SAP để có doanh thu realtime như báo cáo chuẩn”. Viết ít nhất bảy câu hỏi cần chốt theo bảy trục ở mục 2. Chỉ ra hai điều không thể suy từ câu ban đầu. Đầu ra là một form yêu cầu, không phải hướng dẫn cài connector.

### Bài 2. Chọn object trước giao thức

Người dùng R2 muốn giữ analytic model đã được quản trị. Một đồng nghiệp đề nghị đọc internal SQL view vì thử trên máy họ đã thấy dữ liệu. Chọn giữa B và C trong bảng ứng viên, ghi căn cứ và liệt kê ít nhất ba điều còn phải xác minh trước khi chấp nhận đường được giữ lại.

### Bài 3. Đếm theo đúng cấp kết quả

Với `U_AB`, đầu ra X trả chi tiết kỳ 011; đầu ra Y chỉ nhóm COMPANY/CURRENCY cho cùng kỳ. Viết số dòng/khóa/chứng từ kỳ vọng cho X và số nhóm/tổng kỳ vọng cho Y. Giải thích vì sao Y có 4 dòng không có nghĩa là mất bốn dòng chứng từ.

### Bài 4. Đọc thiếu trang và nhân dòng

Ca A chỉ nhận LINE 1–3. Ca B nhận đủ LINE 1–8 nhưng lặp LINE 1. Với mỗi ca, ghi số dòng, số khóa phân biệt và A100/USD. Nêu một phép kiểm mà chỉ so một tổng tiền không thay thế được. Hai ca không áp dụng đồng thời.

### Bài 5. Phân biệt identity tại nguồn và audience

Bản Import được đọc bằng `U_AB`, rồi chuẩn bị chia sẻ cho người chỉ được phép xem A100. Người thiết kế đặt slicer mặc định A100. Quyết định bàn giao hay dừng? Ghi vấn đề cần chứng minh và người phụ trách cần xác nhận, không viết lệnh cấp quyền hoặc cách mở rộng quyền.

### Bài 6. Kết luận đúng khi thiếu bằng chứng triển khai

Một connector có tài liệu hỗ trợ và đã đọc đúng fixture trên Desktop. Chưa có kiểm thử tại nơi refresh dịch vụ. Viết một câu kết luận chính xác và ba hạng mục còn chờ. Sau đó xét biến thể nguồn đối chiếu là S2 ở mục 8.7: chênh A100/USD là bao nhiêu, và có đủ căn cứ gọi là lỗi connector không?

### Tự đối chiếu bài thực hành

<details>
<summary>Gợi ý lời giải Bài 1–6</summary>

**Bài 1:** Cần nguồn/edition/release, đối tượng chuẩn và loại, interface nguồn hỗ trợ, bản Excel/OS/connector/driver, chế độ và yêu cầu độ mới, identity nguồn và audience, nơi chạy/refresh. Chưa biết “doanh thu” định nghĩa thế nào, báo cáo chuẩn dùng snapshot/biến/tiền tệ nào; không suy ra có live hay được cấp quyền chỉ từ “Excel mới nhất”. Có thể hỏi thêm tiêu chí dữ liệu nhưng không tự chọn cấu hình.

**Bài 2:** Giữ C để thử, loại B khỏi yêu cầu R2 vì không đúng hợp đồng analytic model. Còn kiểm phiên bản và điều kiện ứng dụng/add-in, quyền và identity, connectivity/deployment, biến/chiều/measure cần dùng, phạm vi dữ liệu và điều kiện thương mại liên quan. Căn cứ tài liệu không đồng nghĩa một tenant đã đạt.

**Bài 3:** X có 8 dòng/8 khóa/6 chứng từ. Y có 4 nhóm: A100/USD=130, A100/EUR=80, B200/USD=170, B200/EUR=40. Y đã đổi grain theo yêu cầu tổng hợp; so đủ dòng chi tiết phải có bằng chứng khác. Không cộng bốn số khác currency thành một tổng.

**Bài 4:** A có 3 dòng/3 khóa, A100/USD=130 nhưng thiếu các phạm vi còn lại. B có 9 dòng/8 khóa, A100/USD=230. Kiểm tập khóa hai chiều và số lần mỗi khóa xuất hiện phát hiện thiếu/thừa; tổng riêng A100/USD đúng trong A không chứng minh đầy đủ.

**Bài 5:** Dừng chia sẻ cho audience chưa được phép xem B200. Slicer chỉ là lựa chọn hiển thị trong mô tả này, không chứng minh dữ liệu Import được bảo vệ. Chủ dữ liệu/chủ bảo mật và chủ giải pháp tiêu thụ cần xác nhận chính sách, cơ chế và phép thử quyền trên bản dữ liệu theo phạm vi được phê duyệt. Không dùng tài khoản rộng hơn để hợp thức hóa bản đã sao chép.

**Bài 6:** “Đường Desktop đã đạt các phép thử trên fixture được nêu; đường refresh dịch vụ chưa kiểm và chưa đủ điều kiện chấp nhận vận hành.” Còn chờ cấu hình/driver tại host mục tiêu, identity/credential flow được phê duyệt, phép thử refresh và xử lý lỗi theo hợp đồng. S2 thêm -5 USD nên A100/USD là 125 so với S1 là 130; khác snapshot chưa đủ căn cứ gọi là lỗi connector.

</details>

## Câu hỏi tự kiểm tra

1. Giao diện, connector và driver khác nhau ở đâu; vì sao chứng minh một thành phần chưa đủ chấp nhận cả đường đọc?
2. Khi tài liệu không đề cập tổ hợp cần dùng, nên ghi “không hỗ trợ” hay “chưa xác minh”, và thiếu bằng chứng nào cần làm rõ?
3. Vì sao cùng một nền HANA không chứng minh truy vấn SQL giữ nguyên ngữ nghĩa của BW query hoặc analytic model?
4. Mất một dòng số 0 có thể không đổi tổng; điều đó ảnh hưởng thế nào đến bằng chứng hoàn tất tải và truy vết?
5. Vì sao số nhóm COMPANY/CURRENCY không đổi vẫn có thể che một bộ lọc kỳ bị bỏ sót?
6. Chuyển từ Import sang DirectQuery có tự cho phép giữ nguyên kết luận về danh tính, quyền người xem và nơi lưu dữ liệu không?
7. Vì sao đọc được tài liệu sản phẩm hoặc tính đúng fixture không thể thay thế biên bản thử ở host mục tiêu?

<details>
<summary>Gợi ý trả lời tự kiểm tra 1–7</summary>

1. **Giao diện là cách nguồn phục vụ; connector là thành phần công cụ gọi nó; driver hỗ trợ một số đường kết nối.** Chúng phải phù hợp cùng đối tượng, phiên bản và nơi chạy. Một driver hoạt động chưa chứng minh connector giữ đúng biến, dữ liệu hay quyền.
2. **Ghi “chưa xác minh” khi bằng chứng còn thiếu.** Xác định đúng sản phẩm/phiên bản/đối tượng/mode/host, chỉ rõ mệnh đề tài liệu chưa giải đáp và người phụ trách cần xác nhận. Chỉ loại vì không phù hợp khi có căn cứ cho hợp đồng đang xét, không biến sự im lặng thành phủ định toàn sản phẩm.
3. **Công nghệ lưu trữ không phải hợp đồng phân tích.** SQL trên một lớp khác có thể không mang biến, restricted measure, hierarchy hoặc cách tổng hợp của đối tượng chuẩn. Phải chọn đúng đường tiêu thụ và nghiệm thu những ngữ nghĩa được yêu cầu.
4. **Tổng tiền không đo sự hiện diện.** Phải so tập khóa hai chiều, số lần mỗi khóa xuất hiện và số dòng theo hợp đồng; nếu thiếu dòng 0 thì chưa đạt độ phủ dù tổng không đổi. Không chỉ tăng dung sai hoặc bỏ phép kiểm khóa.
5. **Các kỳ có thể cùng xuất hiện trong bốn tổ hợp công ty/tiền tệ.** Gộp kỳ 011 và 012 vẫn cho bốn nhóm nhưng đổi giá trị. Cần bằng chứng bộ lọc có hiệu lực và cùng snapshot, không chỉ đếm dòng kết quả.
6. **Không.** Mode mới thay cách đọc và có thể thay identity, host, cache hoặc lớp bảo vệ. Mở lại các cổng liên quan và thử trong phạm vi được duyệt; DirectQuery không tự đồng nghĩa nguồn nhận người xem cuối.
7. **Đó là các loại bằng chứng khác nhau.** Tài liệu mô tả khả năng và điều kiện; fixture kiểm số học của đề bài; runtime kiểm cấu hình thực tế. Hồ sơ phải ghi rõ phần chưa chạy và không nhận Desktop thay cho đường dịch vụ chưa kiểm.

</details>

## Checklist nghiệm thu

- [ ] Đối tượng được yêu cầu và đối tượng thực đọc trùng nhau; không thay ngầm bằng tầng bên dưới.
- [ ] Hồ sơ ghi đủ nguồn/release, đối tượng, giao diện, ứng dụng/connector/driver, mode, identity và host.
- [ ] Tài liệu SAP và công cụ mô tả cùng tổ hợp; mỗi link gắn với mệnh đề, điều kiện và ngày kiểm cụ thể.
- [ ] Điểm chưa xác minh có nội dung và người phụ trách; không gắn nhãn hỗ trợ hay PASS thay cho bằng chứng còn thiếu.
- [ ] Bộ số tham chiếu cố định cùng năm, kỳ, snapshot, trạng thái, đại lượng, currency và phạm vi được phép.
- [ ] Đầu ra chi tiết được so khóa hai chiều và số lần xuất hiện; đầu ra tổng hợp được so đúng khóa nhóm, không nhầm grain.
- [ ] Fixture R1 kỳ 011 đạt đúng U_A 4 dòng/3 chứng từ và U_AB 8 dòng/6 chứng từ; bốn tổng có currency khớp mục 7.4.
- [ ] Ca thiếu trang, nhân dòng và mất dòng 0 bị phát hiện; không dùng tổng khớp làm bằng chứng duy nhất.
- [ ] Danh tính tại nguồn được xác nhận riêng với audience của bản dữ liệu đã lưu; slicer không được dùng thay kiểm soát truy cập.
- [ ] Host/driver/identity của đường refresh hoặc tương tác mục tiêu có bằng chứng riêng; Desktop chưa đủ thay đường dịch vụ.
- [ ] Hồ sơ tách tài liệu, kỳ vọng/quan sát giả lập và runtime; phần chưa chạy không được đánh dấu PASS.
- [ ] Biên bản không chứa bí mật, có giới hạn kết luận và điều kiện kiểm lại khi đổi cấu hình, đối tượng hoặc hợp đồng.

## Tổng kết

Một kết luận tốt không cần nói “mọi thứ đều hỗ trợ”. Nó cần đủ cụ thể để người tiếp theo biết đường nào có căn cứ, đường nào không phù hợp, những phép kiểm nào đã được làm và còn điều kiện nào ngăn bàn giao.

## Tài liệu tham khảo

Các liên kết dưới đây là nguồn chính thức được dùng để xác minh những điểm sản phẩm trong bài. Fixture, ma trận đánh giá, số liệu và các hồ sơ IF-001/IF-002 là thiết kế học tập tự xây dựng, không phải ma trận chứng nhận của nhà cung cấp.

1. [SAP Help — Exposing Data For Consumption](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/40ec77ec24f244279a81448969a7e769.html): đối chiếu loại artifact và đường tiêu thụ trong Datasphere.
2. [SAP Help — Consume Data in Power BI and Other Clients, Tools, and Apps via ODBC/JDBC](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/4db6f5a329af44509ae422ad707877b2.html?locale=en-US): consumption của exposed views qua database user/Open SQL schema.
3. [SAP Help — Consuming Data via the OData API](https://help.sap.com/docs/SAP_DATASPHERE/43509d67b8b84e66a30851e832f66911/7a453609c8694b029493e7d87e0de60a.html): loại API, đối tượng, xác thực, tham số, phân trang và giới hạn cần tra theo phiên bản.
4. [SAP Help — Consume Data in Microsoft Excel via an SAP Add-In](https://help.sap.com/docs/SAP_DATASPHERE/43509d67b8b84e66a30851e832f66911/ef6e226fc32e48a5b3655fdb1102c0d5.html): đường live qua SAP Analytics Cloud và tên add-in cụ thể.
5. [SAP Help — Consuming Data Exposed by SAP Datasphere, PDF](https://help.sap.com/doc/f8cf57fada6b446c839a252c7c7d8324/cloud/en-US/f4fd00b1962a4bf8917cc9165651095c.pdf): bản tài liệu có thể đọc để đối chiếu các mục consumption khi trang Help tương tác không hiện nội dung.
6. [SAP KBA 3674874 — Analytic Model will not be visible anymore to users accessing via ODBC/JDBC in SAP Datasphere](https://userapps.support.sap.com/sap/support/knowledge/en/3674874): phần công khai có Symptom, Cause và Resolution về internal artifact của analytic model; phân biệt nội dung tài liệu với kiểm thử tenant.
7. [Microsoft Learn — SAP Business Warehouse Application Server](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/application-setup-and-connect): connector, mode và prerequisite của đường BW tương ứng.
8. [Microsoft Learn — Implementation details, SAP BW connector](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/implementation-details): các khác biệt giao diện/ngữ nghĩa cần đưa vào phép thử.
9. [Microsoft Learn — SAP HANA database](https://learn.microsoft.com/en-us/power-query/connectors/sap-hana/overview): điều kiện Excel/Power BI, driver, nền tảng và chế độ của HANA connector.
10. [Microsoft Learn — Overview of single sign-on for on-premises data gateways](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-sso-overview): đối chiếu điều kiện SSO theo nguồn và chế độ, không suy luận từ một nhãn chung.
11. [Microsoft Learn — Manage your data source, SAP HANA](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-enterprise-manage-sap): triển khai data source tại gateway và đường vận hành liên quan.
12. [SAP Help — APIs on SAP Business Accelerator Hub](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2628c891a3a04f05a293c7ca5d23e4b6/1e60f14bdc224c2c975c8fa8bcfd7f3f.html): điểm tra API công khai theo sản phẩm SAP S/4HANA tương ứng.
13. [SAP Help — External API: Exposing a Custom CDS View as OData API](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/f4dcfd6e14b54177b98d6099ddb2014e.html): ví dụ phạm vi Cloud phù hợp, không phải tuyên bố mọi CDS tự là API bên ngoài.
