# Phân biệt tài sản đang hình thành với tài sản đã đưa vào sử dụng

## 1. Phân biệt để quyết định đúng cách ghi nhận và xử lý trên SAP

Một dây chuyền đang lắp đặt và một máy đã sẵn sàng vận hành đều có thể có mã tài sản, số dư trên FI-AA và giá trị trên bảng cân đối kế toán. Điểm phân biệt không nằm ở việc “đã trả tiền chưa” hay “đã tạo asset master chưa”, mà nằm ở giai đoạn hình thành, điều kiện sẵn sàng sử dụng và cách giá trị được quản lý.

Trong SAP, tài sản đang hình thành thường được gọi là Asset under Construction, viết tắt AuC. Đây là đối tượng tập hợp và theo dõi các giá trị đầu tư đang trong quá trình hình thành tài sản. Khi một tài sản hoặc bộ phận đủ điều kiện đưa vào sử dụng, phần giá trị tương ứng được chuyển sang tài sản hoàn thành theo quy trình áp dụng.

Bài học giúp người làm SAP Functional:

- Nhận diện đúng AuC và tài sản hoàn thành từ hồ sơ nghiệp vụ, dữ liệu chủ và chứng từ.
- Giải thích vì sao có giá trị AuC nhưng chưa có khấu hao thông thường.
- Phân biệt tập hợp chi phí, settlement vào AuC và chuyển giá trị từ AuC sang tài sản hoàn thành.
- Kiểm tra ngày giá trị tài sản, điều kiện khấu hao và số liệu FI-AA/G/L trong cùng phạm vi.
- Chẩn đoán trường hợp đã vận hành nhưng còn treo AuC, hoặc tài sản chưa sẵn sàng đã bị khấu hao.

Phạm vi chính là tài sản hữu hình phục vụ hoạt động doanh nghiệp, tập trung FI-AA và liên kết với CO/PS, MM, FI-AP và FI-GL. Bài không xem tài sản thuê, bất động sản đầu tư, tài sản vô hình hay hàng tồn kho là các trường hợp có cùng quy tắc xử lý.

Các con số, company code, asset class, tài khoản và depreciation area trong ví dụ là giả định học tập. Chúng không thay thế chính sách ghi nhận tài sản hoặc chuẩn mực áp dụng cho doanh nghiệp.

## 2. AuC vẫn có thể là tài sản đã ghi nhận trên bảng cân đối

“Tài sản đang hình thành” không đồng nghĩa với “chưa được ghi nhận gì”. Phần chi phí đủ điều kiện có thể đã được ghi nhận thành giá trị AuC trên bảng cân đối, trong khi quá trình xây dựng, lắp đặt hoặc hoàn thiện vẫn tiếp tục.

SAP mô tả AuC là một dạng tài sản hữu hình, thường được trình bày thành chỉ tiêu riêng và cần account determination riêng trong asset class. Với khấu hao, tài liệu phân biệt hạn chế khấu hao thông thường và khả năng có quy tắc thuế đặc biệt. Xem [Assets under Construction, SAP S/4HANA on-premise 2025 FPS01](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/67e323b7117e4c91869c258933f47182/682aba538c95b54ce10000000a174cb4.html?locale=en-us).

Cần tách hai quyết định:

1. Một khoản chi có đủ điều kiện ghi nhận vào giá trị tài sản không?
2. Phần tài sản đó đã sẵn sàng sử dụng theo mục đích dự kiến chưa?

Một khoản có thể đủ điều kiện vào AuC ở câu hỏi thứ nhất nhưng chưa đủ điều kiện chuyển sang tài sản hoàn thành ở câu hỏi thứ hai. Ngược lại, một khoản chi phát sinh trong dự án không tự động đủ điều kiện vốn hóa chỉ vì dự án đang xây tài sản.

### 2.1. Bảng so sánh cốt lõi

| Tiêu chí | Tài sản đang hình thành — AuC | Tài sản hoàn thành, sẵn sàng sử dụng |
|---|---|---|
| Trạng thái kinh tế | Chưa ở trạng thái cần thiết để sử dụng theo mục đích dự kiến đối với phần giá trị đang theo dõi | Đã đáp ứng điều kiện sử dụng đối với tài sản hoặc bộ phận tương ứng |
| Mục tiêu quản lý | Tập hợp, phân loại và truy nguyên giá trị đầu tư | Theo dõi nguyên giá, khấu hao và biến động trong thời gian sử dụng |
| Ghi nhận bảng cân đối | Có thể đã có giá trị tài sản AuC | Có giá trị tài sản hoàn thành theo nhóm phù hợp |
| Dữ liệu chủ | Asset class AuC và liên kết đầu tư theo thiết kế hệ thống | Asset class thích hợp cho loại tài sản nhận |
| Luồng giá trị điển hình | Nhận giá trị từ dự án/WBS hoặc từ nghiệp vụ được hỗ trợ trong mô hình AuC độc lập | Nhận chuyển từ AuC hoặc mua trực tiếp khi tài sản đã sẵn sàng |
| Khấu hao thông thường trong ca chuẩn của bài | Không tính ở book area đang xét | Tính khi thuộc loại tài sản phải khấu hao và đáp ứng điều kiện/cấu hình |
| Số dư sau một lần chuyển một phần | Có thể còn lại cho phần chưa hoàn thành | Nhận đúng phần đã đủ điều kiện |
| Bằng chứng trọng yếu | Chi phí nguồn, tiến độ, hạng mục còn dở dang | Nghiệm thu/bàn giao, khả năng sử dụng, ngày hiệu lực và chứng từ chuyển |
| Điều không thể suy ra chỉ từ tên gọi | Mọi khoản chi trong dự án đều được vốn hóa | Tài sản chắc chắn đang chạy đủ công suất hoặc đã được thanh toán hết |

Trong thực hành, cụm “tài sản đã đưa vào sử dụng” cần được hiểu cùng chính sách kế toán: thời điểm sẵn sàng sử dụng có thể đến trước khi sản xuất thương mại đạt đủ công suất hoặc trước khi doanh nghiệp bắt đầu dùng thực tế do lịch vận hành.

Theo IAS 16 đoạn 55, nguyên tắc bắt đầu khấu hao gắn với việc tài sản đã ở địa điểm và trạng thái cần thiết để có khả năng hoạt động theo dự kiến của ban quản lý. Đây là ví dụ theo IFRS, không phải quy tắc pháp lý chung cho mọi doanh nghiệp. Tham khảo [IAS 16, bản công bố 2021 của IFRS Foundation, đoạn 55](https://www.ifrs.org/content/dam/ifrs/publications/pdf-standards/english/2021/issued/part-a/ias-16-property-plant-and-equipment.pdf?bypass=on#page=14).

### 2.2. Các dấu hiệu dễ gây nhầm

| Dấu hiệu quan sát | Có đủ để kết luận đã đưa vào sử dụng không? | Cần kiểm thêm |
|---|---|---|
| Đã thanh toán 100% cho nhà cung cấp | Không | Tình trạng lắp đặt, thử nghiệm và điều kiện sử dụng |
| Đã có mã tài sản hoàn thành | Không | Mã mới được tạo để chuẩn bị nhận giá trị hay đã có nghiệp vụ thực tế? |
| Master có trường Capitalized on | Không đủ | Nguồn hình thành ngày, loại giao dịch và hồ sơ đưa vào sử dụng |
| Dự án còn mở vì còn hóa đơn cuối | Không đủ để giữ toàn bộ ở AuC | Tài sản hoặc phần tài sản đã sẵn sàng chưa? |
| Dự án đạt 90% ngân sách | Không | Hạng mục nào đã hoàn thành và giá trị nào thuộc hạng mục đó? |
| Máy đã chuyển đến nhà máy | Không | Đã lắp đặt, có khả năng vận hành theo dự kiến chưa? |
| Máy sẵn sàng nhưng tạm chưa có đơn hàng | Không tự động là AuC | Đã hoàn thành điều kiện sử dụng và cách xử lý theo chính sách |
| Tài sản không có khấu hao tháng này | Không đủ để kết luận là AuC | Loại tài sản, key, ngày, useful life, kỳ chạy và giá trị posted |
| Số dư AuC đã bằng 0 | Không đủ để kết luận sử dụng đúng | Giá trị chuyển vào đúng asset, đúng ngày và đúng phạm vi chưa? |

Một khu đất sử dụng cho hoạt động có thể là tài sản hoàn thành nhưng không được khấu hao như máy móc trong một số cơ sở kế toán. Đây là lý do không dùng tiêu chí “có khấu hao hay không” làm định nghĩa duy nhất cho AuC.

## 3. Ba lớp trạng thái phải kiểm riêng

### 3.1. Trạng thái vật chất và khả năng sử dụng

Lớp này trả lời các câu hỏi kỹ thuật: công việc nào đã hoàn thành; máy còn thiếu gì để vận hành; hệ thống phụ trợ đã sẵn sàng chưa; tài sản có thể phục vụ đúng mục đích dự kiến chưa?

Bằng chứng có thể gồm biên bản nghiệm thu, bàn giao, kết quả thử nghiệm, xác nhận của đơn vị sử dụng và hồ sơ phê duyệt mốc hoàn thành. Tên biểu mẫu cụ thể phụ thuộc doanh nghiệp. Không coi một email “sắp xong” hoặc một tỷ lệ tiến độ chung là bằng chứng đủ cho mọi bộ phận tài sản.

Đối với dự án nhiều hạng mục, cần đánh giá theo đơn vị tài sản có thể sử dụng và chính sách phân chia phù hợp. Một máy hoàn thành không đồng nghĩa toàn bộ nhà xưởng hoàn thành; một linh kiện đã nhận không đồng nghĩa cả dây chuyền đã sẵn sàng.

### 3.2. Trạng thái ghi nhận kế toán

Lớp này trả lời: chi phí nào được ghi nhận vào AuC, chi phí nào ghi vào kết quả kinh doanh, giá trị nào cần chuyển sang tài sản hoàn thành và căn cứ ghi nhận là gì?

IFRS Foundation nêu nguyên tắc nhận biết và thành phần giá gốc của tài sản hữu hình trong [trang giới thiệu IAS 16](https://www.ifrs.org/issued-standards/list-of-standards/ias-16-property-plant-and-equipment/): giá mua và chi phí trực tiếp để đưa tài sản đến địa điểm, trạng thái cần thiết là những thành phần cần xem xét. Khi làm SAP Functional, quyết định về chi phí đủ điều kiện phải được chuyển thành quy tắc nghiệp vụ/cấu hình có thể kiểm tra, không suy chỉ từ mã dự án.

Trong ví dụ của bài, các khoản đào tạo và hao hụt bất thường được giả định là chi phí không vốn hóa theo chính sách đã phê duyệt. Giả định này làm dữ liệu đủ để thực hành; không phải khẳng định mọi khoản có tên tương tự trong mọi hoàn cảnh đều được xử lý giống nhau.

### 3.3. Trạng thái xử lý trên SAP

Lớp này trả lời: AuC đã được tạo chưa; nguồn chi phí đã ghi sổ chưa; settlement đã chạy update hay mới mô phỏng; receiver đã nhận giá trị chưa; khấu hao mới planned hay đã posted?

Các trạng thái dự án như released, technically completed hoặc closed điều khiển nghiệp vụ theo thiết kế của ứng dụng. Chúng không tự thay cho phán đoán về điều kiện sẵn sàng sử dụng và cũng không bảo đảm rằng mọi bước kế toán đã thành công.

Ví dụ, một WBS đã được đánh dấu hoàn tất kỹ thuật nhưng job settlement bị lỗi thì tài sản nhận vẫn có thể chưa nhận đúng giá trị. Ngược lại, một dự án vẫn cần mở để nhận hóa đơn bổ sung không làm phần tài sản đã sử dụng tự trở lại giai đoạn hình thành.

| Lớp kiểm tra | Đầu vào chính | Kết quả cần có |
|---|---|---|
| Vật chất/nghiệp vụ | Hồ sơ hoàn thành và khả năng sử dụng | Hạng mục, mốc và phạm vi đã sẵn sàng |
| Kế toán | Chính sách, bản phân loại chi phí và phê duyệt | Giá trị đủ điều kiện và ngày hiệu lực |
| Hệ thống | Master, rule, log, FI-AA/G/L documents | Nghiệp vụ được ghi nhận đúng trên SAP |

Chỉ khi ba lớp nối được, người kiểm tra mới giải thích được vì sao một số tiền đang nằm ở AuC hoặc ở tài sản hoàn thành.

## 4. Các đối tượng SAP tham gia vào quá trình hình thành tài sản

### 4.1. Asset class, AuC và tài sản nhận

Asset class phân nhóm tài sản và cung cấp các tham số, mặc định kiểm soát liên quan. Trong một mô hình AuC, cần xác định đúng class của AuC và class của tài sản hoàn thành, cùng account determination và các valuation settings phù hợp.

Không phân biệt AuC chỉ bằng mô tả “XDCB”, “đang lắp đặt” hoặc đầu số asset. Mô tả giúp đọc nhưng cấu hình class và chứng từ mới cho biết đối tượng được xử lý thế nào.

Tài sản hoàn thành có thể được tạo trước khi chuyển giá trị để chuẩn bị receiver. Việc tạo master không phải là chứng từ chuyển nguyên giá. Nếu chỉ đổi tên AuC thành tên máy hoặc sửa thông tin bộ phận sử dụng, số tiền không tự chuyển sang một asset nhận khác và không chứng minh đúng phân loại G/L.

### 4.2. WBS hoặc đối tượng đầu tư

Trong luồng đầu tư tích hợp, WBS là đối tượng tập hợp chi phí, AuC là đối tượng theo dõi giá trị tài sản đang hình thành. Hai đối tượng có liên kết nhưng có vai trò khác nhau.

Nguồn phát sinh có thể đến từ mua sắm, nhận hàng/dịch vụ, hóa đơn, xuất vật tư hoặc phân bổ hoạt động nội bộ theo quy trình đã triển khai. Số budget hoặc purchase order chưa được ghi nhận thành chi phí thực tế không được lấy làm APC chỉ vì cùng WBS.

SAP mô tả luồng investment profile, WBS, AuC và tài sản nhận trong [Understanding the Asset Under Construction Process](https://learning.sap.com/courses/asset-accounting-processes/understanding-the-asset-under-construction-process_d124520e-df6a-4e98-a08a-ac4f3c3f2c20). Trong mô hình được minh họa, chi phí tập hợp trên WBS, được settlement vào AuC rồi chuyển đến một hoặc nhiều tài sản hoàn thành.

### 4.3. Settlement rule và receiver

Settlement rule xác định đối tượng nhận và cách phân phối giá trị trong luồng settlement. Nó có thể bao gồm tài sản nhận, tỷ lệ hoặc căn cứ phân bổ, phạm vi hiệu lực và các thông tin được loại quy trình hỗ trợ.

Rule không phải biên bản nghiệm thu. Có một receiver hợp lệ mới chứng minh hệ thống biết chuyển đi đâu; vẫn cần bằng chứng giá trị được phép chuyển và thời điểm chuyển.

Không coi một tỷ lệ 60% trên settlement rule là bằng chứng dự án đã hoàn thành 60%. Phải giải thích 60% đó tương ứng với chi phí nào và hạng mục nào. Khi có line item hoặc source-based distribution, giữ dấu vết phân bổ để tránh chuyển cả chi phí của phần chưa sẵn sàng.

### 4.4. Depreciation area, ledger và loại tiền

Một tài sản vật chất có thể được định giá theo nhiều mục đích: sổ sách, thuế hoặc chuẩn mực khác. Các depreciation area có thể có giá trị vốn hóa, useful life hoặc quy tắc khấu hao khác nhau. SAP trình bày phạm vi này trong [Parallel Accounting in Asset Accounting](https://help.sap.com/docs/SAP_S4HANA_ONPREMISE/651d8af3ea974ad1a4d74449122c620e/11a9445269598544e10000000a44538d.html).

Vì vậy, “AuC không khấu hao” trong ca học phải gắn với book area đang xét. Không suy rộng thành mọi area đều không có bất kỳ giá trị điều chỉnh nào. Việc không có ordinary depreciation cũng không tự miễn trừ đánh giá tổn thất hoặc các nghiệp vụ đặc biệt khi có căn cứ áp dụng.

Khi kiểm tổng, chọn cùng company code, ledger/valuation, depreciation area phù hợp, fiscal year/kỳ, currency type và currency. Không cộng hai area định giá song song để tạo một “tổng nguyên giá” vì có thể đếm cùng tài sản vật chất hai lần.

## 5. Hai đường đi của giá trị và ranh giới phiên bản

### 5.1. Luồng đầu tư tích hợp với settlement định kỳ

Mô hình khái quát:

~~~
Chi phí thực tế của dự án/WBS
  → Phân loại phần đủ điều kiện và phần không vốn hóa
  → Settlement định kỳ phần đủ điều kiện vào AuC
  → Hoàn thành toàn bộ hoặc một phần có thể sử dụng
  → Settlement/capitalization sang tài sản nhận
  → Tính và hạch toán khấu hao theo cấu hình
~~~

Có hai lần “chuyển” với mục đích khác nhau:

| Nghiệp vụ | Đi từ đâu đến đâu? | Có chứng minh tài sản đã sẵn sàng chưa? |
|---|---|---|
| Periodic settlement vào AuC | Chi phí trên đối tượng đầu tư sang AuC | Không; tài sản có thể vẫn đang hình thành |
| Chuyển phần hoàn thành | Giá trị AuC sang tài sản nhận | Phải dựa trên điều kiện hoàn thành và hồ sơ tương ứng |

Tài liệu [Settlement of Investment Projects, Public Edition 2608](https://help.sap.com/docs/PRODUCT_ID/c56f622a2edf491b9f1b596b55587009/9be4cd51f30df73ae10000000a44176d.html) phân biệt periodic settlement với full settlement hoặc partial capitalization. Cần đọc đúng mô hình đang triển khai; không dùng từ “đã settlement” mà thiếu sender, receiver và mục tiêu nghiệp vụ.

### 5.2. Event-based settlement và AuC độc lập

Public Edition cũng có lựa chọn event-based settlement trong phạm vi được hỗ trợ. Khi áp dụng, giá trị có thể được chuyển vào AuC theo sự kiện ghi nhận, khác với việc chờ một lần settlement định kỳ. Việc AuC nhận giá trị sớm không có nghĩa tài sản đã hoàn thành.

Tài liệu [Assets Under Construction: Management and Settlement, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/894dbc43f6d34a7aaf23d5fed6794aad.html) nêu các lựa chọn tích hợp CO và AuC độc lập, khuyến nghị luồng Investment Project/WBS và thông báo dự kiến loại bỏ lựa chọn AuC độc lập. Đây là ranh giới của tài liệu 2608; không suy rằng mọi edition đã ngừng hỗ trợ AuC độc lập.

Với hệ thống đang dùng AuC độc lập, nghiệp vụ có thể ghi vào AuC và sau đó phân phối/chuyển đến tài sản hoàn thành bằng công cụ được hỗ trợ. Không lấy các bước của mô hình này áp nguyên sang AuC được tạo từ investment project.

Bài sử dụng luồng settlement định kỳ cho ca số chính. Khi thực hành trên event-based settlement, cần kiểm riêng quy tắc lựa chọn chi phí và khả năng phân loại các khoản không vốn hóa; không mặc định mọi bước sơ bộ của luồng định kỳ đều được hỗ trợ giống hệt.

## 6. Ngày nghiệp vụ và khấu hao: không đọc một trường riêng lẻ

### 6.1. Những ngày cần phân biệt

| Ngày/thông tin | Vai trò khi kiểm tra |
|---|---|
| Ngày nghiệm thu hoặc xác nhận sẵn sàng sử dụng | Bằng chứng nghiệp vụ cho mốc chuyển phần hoàn thành |
| Document date | Ngày trên chứng từ được nhập; không tự quyết định kỳ ghi sổ |
| Posting date | Xác định thời điểm/kỳ hạch toán theo cấu hình |
| Asset value date | Ngày giá trị của nghiệp vụ FI-AA, có vai trò trong tính khấu hao |
| Capitalized on | Trường ngày vốn hóa trong master; cần hiểu cách hệ thống điền |
| Ordinary depreciation start date | Ngày bắt đầu khấu hao thông thường được tính hoặc duy trì theo quy tắc áp dụng |
| Date asset is ready for operation | Thông tin về ngày sẵn sàng; cần phân biệt với dữ liệu thực điều khiển khấu hao |

SAP cho biết asset value date kết hợp period control của depreciation key quyết định kỳ bắt đầu khấu hao. Capitalized on có thể được tự điền từ nghiệp vụ mua sắm đầu tiên nếu còn trống; trường ready for operation mang tính thông tin, không trực tiếp điều khiển phép tính. Xem [Dates in Asset Accounting, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/9736dd51e2193946e10000000a44538d.html).

Điều này tạo hai yêu cầu kiểm tra thực tế:

- Không nhìn một ngày trong master rồi coi đó là bằng chứng độc lập về thời điểm tài sản đã sẵn sàng.
- Không sửa riêng trường ready for operation rồi kỳ vọng khấu hao tự thay đổi đúng, khi asset value date, key hoặc period control vẫn không phù hợp.

Đặc biệt với AuC, trường ngày được tạo từ nghiệp vụ ghi nhận giá trị ban đầu không tự biến AuC thành máy đang sử dụng. Cần đọc đối tượng, class, loại giao dịch và nguồn ngày cùng nhau.

### 6.2. Ví dụ hai cấu hình bắt đầu khấu hao

Giả sử tài sản có giá trị phải khấu hao 480 triệu, thời gian sử dụng 60 tháng, phương pháp đường thẳng. Mức đủ một tháng là 8 triệu. Ngày giá trị nghiệp vụ đưa vào sử dụng là 15/07/2026.

| Giả định period control | Ngày bắt đầu trong ví dụ | Khấu hao đủ tháng 7 |
|---|---|---:|
| Bắt đầu từ đầu tháng chứa asset value date | 01/07/2026 | 8 |
| Bắt đầu từ đầu tháng tiếp theo | 01/08/2026 | 0 |

Đây là hai giả định cấu hình để thấy tác động, không phải yêu cầu chọn cách thứ nhất hoặc thứ hai cho mọi doanh nghiệp. Muốn kết luận đúng phải xem depreciation key, các phương pháp bên trong, useful life, residual value, giá trị từng area và fiscal year variant.

Nếu hệ thống áp dụng quy tắc theo ngày hoặc quy tắc khác, không dùng phép tính tròn tháng ở ví dụ để đánh dấu sai. Trước hết phải xác nhận cơ sở tính mà doanh nghiệp đã phê duyệt.

### 6.3. Planned depreciation không phải posted depreciation

Một tài sản có thể đã có giá trị khấu hao planned nhưng chưa có bút toán posted của kỳ. Việc thấy kế hoạch khấu hao trong FI-AA không chứng minh chi phí khấu hao đã vào G/L.

SAP mô tả depreciation posting run là bước nhận các giá trị planned và hạch toán vào General Ledger Accounting trong [Depreciation Posting Run, Public Edition 2602](https://help.sap.com/docs/SAP_S4HANA_CLOUD/9e68f95f727744cf915ee5b38e792aa8/0d357657a11a0522e10000000a44147b.html?locale=tr-TR&state=PRODUCTION&version=2602.500). Khi kiểm tháng đầu, cần đọc đồng thời kế hoạch tính và kết quả run/chứng từ hạch toán.

Ví dụ: sau settlement ngày 18/07, tài sản đã có planned depreciation tháng 7 là 8. Đến ngày 20/07 chưa chạy depreciation posting run thì posted của tháng có thể vẫn bằng 0. Đây không phải bằng chứng rằng tài sản vẫn là AuC. Đến sau lần chạy update thành công, đối chiếu số posted và chứng từ G/L tương ứng.

## 7. Ca số chính: hai hạng mục hoàn thành ở hai thời điểm

### 7.1. Dữ kiện và phạm vi

Công ty P100 xây dựng một cụm thiết bị gồm hạng mục A và B. Chọn ledger 0L và depreciation area 01 làm book valuation trong ví dụ; đây là ánh xạ giả định của hệ thống thực hành. Đơn vị triệu VND, cùng company code currency, năm tài chính trùng năm dương lịch.

Dự án dùng WBS P-26-10, liên kết AuC 900100-0. Hạng mục A khi hoàn thành nhận vào asset 100500-0. Hạng mục B chưa sẵn sàng và còn tiếp tục được theo dõi trên AuC. Không có tỷ giá, impairment, special depreciation, prior-year acquisition hoặc điều chỉnh ngoài các dữ kiện được nêu.

Đến 30/06/2026, các chi phí thực tế đã ghi sổ được phân loại như sau:

| Khoản chi thực tế | Tổng | Thuộc A | Thuộc B | Quyết định trong ca học |
|---|---:|---:|---:|---|
| Thiết bị và bộ phận chính | 600 | 400 | 200 | Đủ điều kiện vào giá trị tài sản |
| Vận chuyển trực tiếp | 40 | 25 | 15 | Đủ điều kiện vào giá trị tài sản |
| Lắp đặt trực tiếp | 120 | 60 | 60 | Đủ điều kiện vào giá trị tài sản |
| Hoạt động nội bộ trực tiếp | 40 | 15 | 25 | Đủ điều kiện vào giá trị tài sản |
| Đào tạo người vận hành | 30 | Theo dõi riêng | Theo dõi riêng | Ghi chi phí theo giả định chính sách |
| Hao hụt bất thường | 20 | Theo dõi riêng | Theo dõi riêng | Ghi chi phí theo giả định chính sách |
| Tổng chi phí dự án đã ghi nhận | 850 | 500 đủ điều kiện | 300 đủ điều kiện | 800 vào tài sản, 50 vào chi phí |

Các số chi phí không bao gồm thuế được khấu trừ. Có ngân sách dự án 1.000, hồ sơ đơn mua hàng trị giá 900 và khoản ứng trước cho nhà cung cấp 100; ba số này là các thông tin quản lý riêng, không phải các chi phí bổ sung để cộng vào bảng 850.

Khoản ứng trước chưa được dùng như một khoản chi phí hình thành tài sản trong ca này. Cách hạch toán và clearing khoản ứng trước cần theo luồng MM/FI-AP/FI-AA thực tế; không cộng cả ứng trước lẫn hóa đơn cho cùng một nghĩa vụ vào nguyên giá.

Tại 30/06, cả A và B còn trong giai đoạn lắp đặt. Ngày 15/07, A đã được xác nhận đủ điều kiện sử dụng theo mục đích dự kiến; B chưa hoàn thành. Tổng chi phí đủ điều kiện đến thời điểm chuyển vẫn là 800.

### 7.2. Bước tập hợp chi phí và settlement vào AuC

Trong kỳ, các nghiệp vụ nguồn làm phát sinh 850 chi phí trên WBS. Người phụ trách phân loại và xử lý phần đủ điều kiện 800 vào AuC; phần 50 không vốn hóa được giữ ở kết quả kinh doanh và phân bổ đến đối tượng chịu chi phí phù hợp.

Bảng luồng giá trị cần đọc như sau:

| Góc nhìn | Giá trị | Giải thích |
|---|---:|---|
| Chi phí thực tế nguồn trên WBS, trước settlement | 850 | Bao gồm cả phần đủ và không đủ điều kiện |
| Phần được chuyển vào AuC | 800 | Tạo giá trị tài sản đang hình thành |
| Phần không vốn hóa | 50 | Không được giấu trong AuC |
| Số dư AuC tại 30/06 | 800 | Chưa có phần nào chuyển thành tài sản hoàn thành |

Nếu hệ thống hiển thị 850 nguyên phát trên WBS sau settlement, đó có thể là số phát sinh nguồn trong báo cáo. Cần xem cả dòng credit settlement và số dư net. Không cộng “WBS actual 850” với “AuC 800” rồi gọi 1.650 là tổng đầu tư đã ghi nhận.

Trong mô hình của ca học, WBS được xử lý hết 850: 800 đến AuC, 50 đến cost center. Việc phân bổ 50 đến cost center là chuyển đối tượng chịu chi phí trong quản trị; không có nghĩa phát sinh thêm 50 chi phí lần thứ hai.

### 7.3. Minh họa bút toán ở mức bản chất

Các dòng dưới đây chỉ diễn giải bản chất kế toán, không phải bộ bút toán đầy đủ để nhập vào một hệ thống bất kỳ. Chứng từ thực tế phụ thuộc tích hợp mua sắm, loại tài khoản chi phí/settlement, technical clearing và cấu hình.

~~~
1. Nghiệp vụ nguồn trong quá trình đầu tư:
   Nợ các chi phí/giá trị tập hợp trên đối tượng đầu tư     850
   Có các tài khoản đối ứng nguồn                        850

2. Ghi nhận phần đủ điều kiện vào AuC qua settlement:
   Nợ tài khoản tài sản đang hình thành                  800
   Có tài khoản đối ứng ghi nhận vốn hóa/settlement      800

3. Phần không vốn hóa còn ở kết quả kinh doanh:
   Chi phí thuần theo giả định của ca học                 50
~~~

Các tài khoản đối ứng nguồn không nhất thiết chỉ là phải trả nhà cung cấp; chi phí hoạt động nội bộ có luồng đối ứng khác. Không lập thêm hóa đơn phải trả 850 chỉ để khớp ví dụ.

Tại 30/06, hai phép kiểm là:

~~~
850 chi phí nguồn = 800 đủ điều kiện + 50 không vốn hóa
Giá trị tài sản = AuC 800 + tài sản hoàn thành 0 = 800
~~~

Đối chiếu số lượng hóa đơn hoặc số tiền đã trả không thay thế được hai phép kiểm này. Một phần nghĩa vụ có thể chưa thanh toán nhưng chi phí đủ điều kiện đã được ghi nhận.

### 7.4. Chuyển riêng hạng mục A khi đã sẵn sàng

Hồ sơ ngày 15/07 xác định A đủ điều kiện sử dụng. Bảng truy nguyên chi phí cho A là 400 + 25 + 60 + 15 = 500. Không dùng 50% số hạng mục hoặc 90% tiến độ dự án để thay cho bảng này.

Asset nhận 100500-0 được thiết lập đúng class, tổ chức sử dụng và valuation parameters. Settlement/chuyển giá trị chỉ chọn phần A:

~~~
Nợ tài khoản tài sản hoàn thành — A                    500
Có tài khoản AuC                                      500
~~~

Sau nghiệp vụ:

| Đối tượng | Trước chuyển | Biến động | Sau chuyển |
|---|---:|---:|---:|
| AuC 900100-0 | 800 | −500 | 300 |
| Tài sản hoàn thành A | 0 | +500 | 500 |
| Tổng APC của hai đối tượng | 800 | 0 | 800 |

Chuyển từ AuC sang tài sản hoàn thành không tạo thêm giá mua mới và không tự phát sinh một khoản phải trả mới cho nhà cung cấp. Đây là thay đổi nơi theo dõi và phân loại giá trị tài sản đã được ghi nhận.

B còn 300 ở AuC phải nối với đúng chi phí 200 + 15 + 60 + 25. Có số dư AuC sau chuyển một phần không phải lỗi nếu phần còn lại có căn cứ chưa hoàn thành.

### 7.5. Khấu hao A sau chuyển

Giả định A có APC 500, residual value 20 và useful life 60 tháng. Phương pháp đường thẳng, không có thay đổi ước tính hoặc nghiệp vụ khác. Depreciation key/period control được xác nhận bắt đầu từ đầu tháng chứa asset value date.

Hồ sơ nghiệp vụ xác nhận ngày sẵn sàng 15/07. Trong ca học, posting date là 18/07, asset value date được kiểm và ghi nhận 15/07; ordinary depreciation start được xác định 01/07.

~~~
Giá trị phải khấu hao = 500 − 20 = 480
Khấu hao đủ tháng = 480 / 60 = 8
Khấu hao tháng 7 dự kiến = 8
~~~

Sau khi depreciation posting run tháng 7 chạy update thành công:

| Đối tượng tại 31/07 | APC | Khấu hao lũy kế trong ca học | Giá trị còn lại |
|---|---:|---:|---:|
| A — tài sản hoàn thành | 500 | 8 | 492 |
| B — còn trên AuC | 300 | 0 khấu hao thông thường | 300 |
| Tổng | 800 | 8 | 792 |

Bút toán bản chất của lần khấu hao là Nợ chi phí khấu hao 8, Có hao mòn/khấu hao lũy kế 8. G/L phải nối với số posted; cột planned chưa được hạch toán không được dùng làm bằng chứng đã vào chi phí.

Toàn bộ ca học có thể kiểm bằng cầu nối:

~~~
850 chi phí nguồn
  = 800 APC tài sản + 50 chi phí không vốn hóa

Sau khấu hao tháng 7:
850
  = 792 giá trị còn lại của tài sản
    + 50 chi phí không vốn hóa
    + 8 chi phí khấu hao
~~~

Cầu nối này chỉ áp dụng trong các giả định đã nêu, không phải công thức chung cho mọi bảng cân đối có thuế, tỷ giá, công nợ hoặc các nghiệp vụ khác.

### 7.6. Ba cách làm sai và ảnh hưởng định lượng

| Cách làm sai | Kết quả sai tại 31/07 | Nguyên nhân |
|---|---|---|
| Giữ nguyên toàn bộ 800 ở AuC | Không ghi đúng 500 tài sản hoàn thành và bỏ khấu hao 8 trong ca học | Chưa xử lý mốc A đã sẵn sàng |
| Chuyển toàn bộ 800 sang A | A bị ghi tăng 300 và AuC thiếu 300 | Gộp phần B chưa hoàn thành |
| Cộng khoản không vốn hóa 50 vào A | A có APC 550 thay vì 500 | Không tách điều kiện vốn hóa |

Trong trường hợp chuyển toàn bộ 800 sang A, nếu còn dùng residual 20 và useful life 60 tháng như A thì hệ thống có thể tính mức 13 mỗi tháng thay vì 8 theo giả định đường thẳng: (800 − 20) / 60 = 13. Sai lệch 5 là hậu quả của cơ sở nguyên giá sai, không chỉ là “lỗi khấu hao”.

Trong trường hợp ghi thêm 50 vào A, nếu giữ nguyên các tham số khác thì mức đủ tháng là 530/60, không còn là 8. Cần sửa nguyên nhân phân loại chi phí trước khi xem xét điều chỉnh depreciation key.

## 8. Hoàn thành một phần, hóa đơn đến sau và chi phí phát sinh thêm

### 8.1. Partial capitalization không phải tỷ lệ tiến độ chung

Chuyển một phần có ý nghĩa khi có phần tài sản được xác định rõ và đủ điều kiện sử dụng, cùng giá trị truy nguyên hoặc phương pháp phân bổ được phê duyệt. Không tự chọn một tỷ lệ chỉ vì phần trăm đó giúp AuC giảm về một số đẹp.

Ví dụ, 70% chi phí đã phát sinh không bảo đảm có 70% công năng sử dụng. Ngược lại, một máy riêng đã chạy được có thể cần chuyển toàn bộ chi phí đủ điều kiện của máy ấy dù tổng công trình mới hoàn thành 40%.

Với một hệ thống tích hợp chưa thể vận hành nếu thiếu bộ phận thiết yếu, không tách tùy ý bộ phận đã giao để bắt đầu khấu hao. Cần đơn vị kỹ thuật và kế toán xác định ranh giới tài sản có thể sử dụng.

Tài liệu [Settlement of an Asset under Construction, SAP ERP EHP8](https://help.sap.com/docs/SAP_ERP_SPV/293e92f54872474fbed03a40a3262ccb/7432ba538c95b54ce10000000a174cb4.html) trình bày khả năng phân phối giá trị và chuyển AuC sang tài sản nhận. Các chi tiết transaction type hoặc thủ tục của tài liệu ERP không được áp như mặc định cho mọi luồng Public Edition.

### 8.2. Chưa nhận hóa đơn cuối không tự quyết định ngày sử dụng

Một tài sản có thể đã sẵn sàng trong khi hồ sơ nhà cung cấp chưa hoàn tất. Cần xác định giá trị phải ghi nhận theo chính sách và chứng từ hiện có; không giữ tài sản ở AuC chỉ vì còn một hóa đơn chưa đến.

Tuy nhiên, không tự tạo khoản ước tính hoặc dự phòng chỉ để ép hoàn tất settlement. Phải sử dụng cơ chế ghi nhận phù hợp đã được doanh nghiệp cho phép, kiểm phần ứng trước và tránh ghi nhận hai lần khi hóa đơn thật đến.

SAP nêu riêng các vấn đề hóa đơn cuối và ứng trước trong [Execute Settlement for Assets Under Construction, scope 5KF](https://help.sap.com/docs/s4hana-cloud-best-practices/asset-under-construction-additional-depreciation-area-5kf-si/execute-settlement-for-assets-under-construction-periodic-processing). Đây là hướng dẫn theo một scope cụ thể; cần đối chiếu edition và quy trình của hệ thống trước khi dùng các bước kỹ thuật.

### 8.3. Chi phí đến sau cần phân loại lại theo bản chất

Sau khi A đã sử dụng, một hóa đơn mới có thể liên quan:

| Bản chất khoản phát sinh | Câu hỏi xử lý |
|---|---|
| Chi phí thuộc giai đoạn hình thành A nhưng đến muộn | Đã được ghi nhận/ước tính trước chưa, có trùng không, cần xử lý ở kỳ nào? |
| Nâng cấp đủ điều kiện tạo lợi ích bổ sung | Ghi tăng tài sản nào, có cần phân biệt bộ phận hoặc useful life không? |
| Bảo trì thông thường | Có phải chi phí kỳ thay vì giá trị tài sản không? |
| Chi phí của B còn đang làm | Có đang bị chuyển nhầm vào A chỉ vì cùng dự án không? |
| Điều chỉnh giảm/credit memo | Liên quan tài sản và phần chi phí nào, có tác động khấu hao không? |

Không sửa tất cả asset value date về ngày hiện tại để tránh khấu hao truy bổ sung. Cũng không lùi mọi chứng từ về ngày nghiệm thu cũ bất kể kỳ đã đóng. Phải xác định đúng nghiệp vụ, kiểm kỳ kế toán và xử lý bằng chức năng được hỗ trợ.

### 8.4. Dự án ngừng hoặc hủy không phải tài sản đưa vào sử dụng

AuC bị đình hoãn lâu có thể cần đánh giá khả năng thu hồi và phương án xử lý, tùy căn cứ kế toán. Chuyển sang asset hoàn thành chỉ để số dư AuC không còn tồn lâu sẽ che vấn đề thay vì giải quyết.

Tương tự, một tài sản đã hoàn thành nhưng tạm ngừng vì thiếu đơn hàng không tự trở thành AuC. Thay đổi tình trạng sử dụng cần được đánh giá theo bản chất và chính sách; không đảo lại toàn bộ nghiệp vụ hình thành tài sản chỉ vì sản lượng bằng 0.

## 9. Quy trình kiểm chứng trên SAP từ hồ sơ đến G/L

Mục tiêu của quy trình là chứng minh trạng thái và giá trị, không chỉ làm cho job chạy không báo lỗi. Chọn chức năng thực tế theo edition, business role và loại quy trình đang dùng.

### Bước 1 — Xác định mô hình và phạm vi kiểm tra

Ghi rõ company code, asset/AuC, WBS hoặc đối tượng đầu tư, ledger/valuation, depreciation area, loại tiền và ngày chốt. Xác định đang dùng settlement định kỳ, event-based hay AuC độc lập.

Trong mô hình investment measure được SAP mô tả, đối tượng nhận hạch toán nguồn là WBS/order; không ghi trực tiếp nghiệp vụ mua sắm thông thường vào AuC liên kết như với AuC độc lập. Xem [Executing Period-End Closing Procedures](https://learning.sap.com/courses/exploring-investment-projects-in-sap-s-4hana/executing-period-end-closing-activities_a362398a-e47c-45fd-b16f-39bce45fb32f). Khi gặp lỗi account assignment, kiểm loại đối tượng trước khi đề nghị bỏ kiểm soát.

### Bước 2 — Chốt phần đã sẵn sàng và phần còn dở dang

Lấy hồ sơ nghiệp vụ, đối chiếu hạng mục với asset nhận và ngày hiệu lực. Nếu chỉ A sẵn sàng, câu hỏi cần xử lý là giá trị của A, không phải làm thế nào để đưa toàn bộ dự án về số dư 0.

Lập bảng truy nguyên từ hạng mục đến chứng từ/cost source. Khi chi phí chung cần phân bổ, giữ căn cứ phân bổ được phê duyệt và giải thích vì sao hợp lý với các tài sản nhận.

### Bước 3 — Kiểm dữ liệu chủ của sender và receiver

| Đối tượng | Nội dung cần kiểm |
|---|---|
| AuC | Company code, asset class, liên kết WBS, cách settlement, valuation areas |
| Tài sản nhận | Đúng asset/subnumber, class, mô tả, bộ phận sử dụng, cost center/profit center theo thiết kế |
| Điều kiện khấu hao | Depreciation key, useful life, residual value, ngày và tham số từng area |
| Settlement | Receiver được phép, cách phân bổ, thời gian hiệu lực và phạm vi áp dụng |
| Tổ chức và G/L | Account determination, các tài khoản giá trị tài sản và khấu hao phù hợp |

Kiểm từng area cần dùng; không chỉ thấy area đầu tiên đúng rồi kết luận toàn bộ valuation đúng. Tài sản nhận thuộc sai company code hoặc thiếu area liên quan có thể tạo lỗi hoặc kết quả không phù hợp với kỳ vọng.

### Bước 4 — Kiểm chi phí nguồn và phần đủ điều kiện

Tách budget, commitment, actual cost, ứng trước và thuế có xử lý riêng. Lấy các chứng từ đã ghi sổ đến ngày chốt và kiểm bút toán đảo/credit memo.

Giữ đủ khóa chứng từ: company code, fiscal year, document và item; với nguồn MM/CO/PS, giữ cả liên kết nguồn tương ứng. Không giả định số invoice nhà cung cấp, accounting document và settlement document là cùng một số.

Khi cộng chi phí đã vốn hóa, không cộng lại cùng dòng ở cả báo cáo WBS nguồn và AuC receiver. Báo cáo nguồn phục vụ truy nguyên; báo cáo số dư phục vụ xác định vị trí giá trị tại ngày chốt.

### Bước 5 — Mô phỏng, kiểm kết quả rồi ghi nhận nghiệp vụ phù hợp

Dùng khả năng test/simulate của chức năng đang triển khai. Kiểm sender, receiver, số tiền, ledger/area, document/posting/asset value date, tài khoản dự kiến và số dư còn lại.

Test run thành công không phải update run thành công. Sau khi ghi nhận chính thức theo quy trình của doanh nghiệp, lưu log, số chứng từ và kết quả thực tế; không chỉ lưu màn hình trước khi bấm lưu.

Nếu quy trình không cho thao tác như dự kiến, đọc thông báo và phạm vi hỗ trợ. Không thay status dự án tùy tiện hoặc mở rộng receiver chỉ để vượt qua kiểm tra.

### Bước 6 — Đối chiếu giá trị sau settlement/chuyển

Dùng công thức có dấu, cùng loại tiền:

~~~
AuC cuối = AuC đầu
          + Giá trị vào AuC
          − Giá trị chuyển sang tài sản hoàn thành
          ± Điều chỉnh có bằng chứng

APC tài sản nhận cuối = APC đầu
                        + Giá trị nhận từ AuC
                        + Mua sắm/bổ sung khác
                        − Giảm/chuyển đi
                        ± Điều chỉnh có bằng chứng
~~~

Đối chiếu một nghiệp vụ chuyển phải thấy giảm ở sender và tăng ở receiver phù hợp. Trong ca thuần chuyển nội bộ cùng valuation, tổng APC không tăng. Nếu có sự khác biệt do phạm vi valuation, giao dịch khác hoặc cơ chế đặc biệt, phải giải thích riêng.

Không gọi chênh lệch giữa hai báo cáo là lỗi ghi sổ trước khi kiểm cả hai đang cùng ngày, ledger, area và currency type. Không so số dư net book value với nguyên giá rồi gọi phần khấu hao là mất tài sản.

### Bước 7 — Kiểm khấu hao planned và posted

Xem bảng giá trị của tài sản nhận, kỳ bắt đầu và mức khấu hao dự kiến. Sau lần chạy update, kiểm posted depreciation, log và chứng từ G/L của kỳ.

SAP mô tả các chỉ tiêu APC, accumulated depreciation, net book value cùng planned/posted trong [Manage Fixed Assets, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/aec7ecb2ee11437bbbc2041572be9612.html?q=Post+Asset+Revaluation). Cần chọn đúng phiên bản app của tenant; không giả định mọi release có cùng giao diện.

Với ca mục 7, bộ kiểm sau tháng 7 phải cho thấy A có APC 500, posted depreciation 8, NBV 492; AuC còn 300 và không có ordinary depreciation trong area đang xét.

### Bước 8 — Bàn giao kết luận kèm phần còn phải xử lý

Một kết luận nên có ba phần: giá trị đã chuyển, số dư còn lại có căn cứ và các việc chưa hoàn thành. Ví dụ:

“Đã chuyển 500 triệu của hạng mục A từ AuC sang asset 100500-0, cùng ledger/area và ngày hiệu lực đã xác nhận. AuC còn 300 triệu thuộc B chưa hoàn thành. Khấu hao tháng 7 của A đã posted 8 triệu. Còn theo dõi hóa đơn/chi phí bổ sung theo danh sách riêng.”

Không kết luận “dự án đã xong” nếu mới hoàn thành bước kế toán cho A. Cũng không kết luận “tài sản đang hình thành” chỉ vì báo cáo dự án vẫn giữ dòng chi phí nguồn.

## 10. Chẩn đoán tình huống sai phân loại hoặc sai giá trị

| Hiện tượng | Khả năng cần kiểm | Bằng chứng/phép kiểm | Hướng xử lý |
|---|---|---|---|
| Máy vận hành nhiều tháng nhưng còn toàn bộ ở AuC | Chưa chuyển phần hoàn thành | Hồ sơ sử dụng, receiver, log settlement | Xác định giá trị/ngày và nghiệp vụ còn thiếu |
| AuC có ordinary depreciation ngoài kỳ vọng | Sai class, key hoặc valuation parameters | Master theo area và kết quả tính | Kiểm cấu hình và dữ liệu nguồn trước khi sửa |
| Final asset có APC nhưng khấu hao posted bằng 0 | Chưa đến kỳ bắt đầu hoặc chưa chạy posting | Ngày, period control, planned, run log | Phân biệt lỗi tính với lỗi/chưa hạch toán |
| Chỉ sửa ready for operation mà khấu hao không đổi | Sửa trường thông tin | Asset value date, key và depreciation start | Xử lý đúng dữ liệu điều khiển |
| AuC còn số dư sau partial settlement | Có phần chưa hoàn thành hoặc bỏ sót dòng | Cost breakdown và số chuyển | Giữ phần hợp lý; điều tra phần không giải thích |
| AuC về 0 nhưng receiver sai | Rule hoặc receiver không đúng | Settlement document và asset nhận | Điều chỉnh theo quy trình, giữ truy nguyên |
| Tổng APC tăng sau chuyển nội bộ | Đếm đôi hoặc có nghiệp vụ mua mới trùng | Sender giảm/receiver tăng, khóa chứng từ | Loại trùng dữ liệu hoặc xử lý nghiệp vụ sai |
| Nguyên giá lớn bằng budget/PO thay vì actual | Dùng nhầm chỉ tiêu | So budget, commitment và chứng từ ghi sổ | Dựng lại giá trị từ actual đủ điều kiện |
| Có cả ứng trước và hóa đơn trong nguyên giá | Đếm hai lần cùng khoản | Luồng ứng trước, invoice, clearing | Đối chiếu nguồn và xử lý đúng nghiệp vụ |
| Area này đã nhận, area khác khác giá trị | Quy tắc valuation hoặc phạm vi khác | Settlement và values từng area | Phân biệt chênh hợp lệ với thiếu cấu hình |
| Test run xanh nhưng không có giá trị mới | Chưa update hoặc update lỗi | Job mode, log, số chứng từ | Xác minh ghi nhận thật |
| Một khoản không vốn hóa nằm ở AuC | Thiếu phân loại/rule phù hợp | Cost source và quyết định kế toán | Xử lý phân loại; không chỉ sửa mô tả |
| Hóa đơn muộn làm phát sinh AuC trở lại | Chi phí bổ sung chưa được xử lý đến receiver | Invoice, ước tính cũ, settlement mới | Chống ghi trùng và xử lý phần bổ sung |
| Dự án hủy nhưng được chuyển thành final asset | Dùng chuyển vốn hóa để che tồn đọng | Quyết định hủy và khả năng sử dụng | Đánh giá phương án xử lý có căn cứ |

Không xử lý bằng cách sửa trực tiếp bảng dữ liệu tài sản hoặc tự tạo bút toán G/L bù tổng mà bỏ qua FI-AA. Cần giữ liên kết giữa dữ liệu tài sản, nghiệp vụ nguồn và G/L trong chức năng được hệ thống hỗ trợ.

### Kiểm tra nhanh khi tài sản đã sử dụng nhưng chưa khấu hao

Đi theo chuỗi:

~~~
Đã xác nhận điều kiện sử dụng?
  → Đã có receiver và chuyển đúng giá trị?
  → Asset value date và depreciation parameters đúng?
  → Kỳ đang kiểm đã thuộc thời gian tính?
  → Planned depreciation đúng?
  → Posting run đã update thành công?
  → Posted FI-AA và chứng từ G/L nối được?
~~~

Chuỗi này giúp khoanh lỗi. Nếu chưa có APC trên receiver, chỉnh depreciation key thường chưa giải quyết nguyên nhân đầu tiên. Nếu planned đúng nhưng posted thiếu, cần kiểm posting run trước khi đổi ngày bắt đầu.

## 11. Bài thực hành độc lập

### 11.1. Dữ liệu

Công ty Q200 theo dõi dự án gồm hai hạng mục R1 và R2. Dùng settlement định kỳ vào AuC 900200-0. Chọn ledger 0L, book depreciation area 01, company code currency VND, đơn vị triệu VND. Không có ngoại tệ, thuế trong số chi phí, bút toán năm trước hoặc các điều chỉnh khác.

Đến 31/08/2026, chi phí thực tế đã ghi nhận và phân loại được phê duyệt:

| Khoản | Tổng | Phần R1 | Phần R2 | Xử lý trong đề |
|---|---:|---:|---:|---|
| Thiết bị | 480 | 300 | 180 | Đủ điều kiện vào giá trị tài sản |
| Vận chuyển | 30 | 18 | 12 | Đủ điều kiện vào giá trị tài sản |
| Lắp đặt | 60 | 30 | 30 | Đủ điều kiện vào giá trị tài sản |
| Hoạt động nội bộ trực tiếp | 30 | 12 | 18 | Đủ điều kiện vào giá trị tài sản |
| Đào tạo | 20 | Theo dõi riêng | Theo dõi riêng | Không vốn hóa |
| Hao hụt bất thường | 10 | Theo dõi riêng | Theo dõi riêng | Không vốn hóa |
| Tổng | 630 | Tự tính | Tự tính | Tự phân loại |

Ngân sách là 720. Hồ sơ PO có tổng trị giá 650. Đã có khoản ứng trước nhà cung cấp 80, chưa dùng như chi phí thực tế bổ sung trong bảng trên. Không cộng các số quản lý này vào 630.

Periodic settlement đã chuyển đúng toàn bộ phần đủ điều kiện vào AuC cuối tháng 8. Phần không vốn hóa được xử lý đến cost center, không phát sinh thêm chi phí ngoài 630.

Ngày 12/09, R1 đã được xác nhận sẵn sàng sử dụng; R2 còn thiếu phần lắp đặt thiết yếu và chưa sẵn sàng. Asset 200360-0 được tạo để nhận R1, useful life 36 tháng, residual value 0. Trong mô hình của đề, period control bắt đầu khấu hao từ đầu tháng tiếp theo tháng chứa asset value date.

Ngày 20/09 đã chạy update thành công nghiệp vụ chuyển đúng phần R1, asset value date 12/09. Không có chi phí mới trong tháng 9 hoặc tháng 10. Depreciation posting run các kỳ cần thiết đều được chạy update thành công.

Người phụ trách cung cấp ba nhận định:

- “Dự án mua sắm đạt 80%, nên nên chuyển 80% số dư AuC.”
- “Asset R1 được tạo từ tháng 8 nên phải khấu hao từ tháng 8.”
- “Báo cáo AuC có tổng phát sinh Nợ ban đầu 600 nên số dư sau chuyển vẫn là 600.”

### 11.2. Yêu cầu tự giải

1. Tính số tiền đủ điều kiện ghi vào AuC và số không vốn hóa. Giải thích vì sao không dùng 720, 650 hoặc 80 thay cho số chi phí đủ điều kiện.
2. Tính giá trị chuyển sang R1 và số dư AuC còn lại cho R2. Đánh giá nhận định dùng 80%.
3. Xác định tháng bắt đầu khấu hao R1 theo giả định period control của đề.
4. Lập bảng APC, posted depreciation và NBV tại 30/09 và 31/10 cho R1 và AuC.
5. Dựng cầu nối từ 630 chi phí nguồn đến giá trị tài sản và chi phí sau khi hạch toán khấu hao tháng 10.
6. Giải thích cần xem những dòng nào để bác bỏ hoặc xác nhận nhận định “AuC vẫn còn 600”.
7. Nêu bốn nhóm bằng chứng cần giữ để xác nhận đã phân biệt và xử lý đúng phần hoàn thành với phần còn dở dang.

Hãy tự lập bảng trước khi đọc phần đáp án. Đề đã quy định điều kiện vốn hóa và period control; không cần tự suy đoán mã depreciation key hoặc dùng quy tắc của một hệ thống khác.

## 12. Đáp án và giải thích

### 12.1. Chi phí đủ điều kiện

~~~
Đủ điều kiện vào AuC = 480 + 30 + 60 + 30 = 600
Không vốn hóa = 20 + 10 = 30
Tổng actual cost = 600 + 30 = 630
~~~

720 là budget, 650 là chỉ tiêu PO và 80 là ứng trước được theo dõi riêng. Chúng có mục đích quản lý/ghi nhận khác với APC hình thành từ bảng chi phí đã được phân loại. Không cộng một khoản ứng trước và hóa đơn chi phí cho cùng nghĩa vụ thành hai lần nguyên giá.

Cuối tháng 8, AuC có giá trị 600 trong phạm vi của đề; chưa có tài sản hoàn thành nhận giá trị.

### 12.2. Chuyển đúng phần R1

~~~
R1 = 300 + 18 + 30 + 12 = 360
R2 = 180 + 12 + 30 + 18 = 240
Tổng = 360 + 240 = 600
~~~

Nghiệp vụ chuyển có bản chất Nợ tài sản hoàn thành R1 là 360, Có AuC là 360. AuC còn 240, phù hợp với R2 chưa sẵn sàng.

80% của 600 bằng 480, cao hơn giá trị có căn cứ của R1 là 120. Chỉ tiêu tiến độ mua sắm không chứng minh có thêm 120 chi phí thuộc phần đã đủ điều kiện sử dụng.

### 12.3. Thời điểm bắt đầu khấu hao

Ngày giá trị là 12/09. Theo giả định bắt đầu từ tháng sau, ordinary depreciation bắt đầu 01/10/2026. Việc tạo asset master từ tháng 8 không tạo ra nguyên giá hoặc kỳ khấu hao tháng 8.

~~~
Khấu hao đủ tháng = (360 − 0) / 36 = 10
Khấu hao tháng 9 = 0
Khấu hao tháng 10 = 10
~~~

Nếu hệ thống thật có period control khác, số kỳ đầu có thể khác; nhưng khi giải đề phải giữ đúng giả định đã cho.

### 12.4. Bảng giá trị tại hai ngày chốt

| Ngày chốt | Đối tượng | APC | Posted depreciation lũy kế | NBV |
|---|---|---:|---:|---:|
| 30/09 | R1 | 360 | 0 | 360 |
| 30/09 | AuC còn lại — R2 | 240 | 0 ordinary depreciation | 240 |
| 30/09 | Tổng | 600 | 0 | 600 |
| 31/10 | R1 | 360 | 10 | 350 |
| 31/10 | AuC còn lại — R2 | 240 | 0 ordinary depreciation | 240 |
| 31/10 | Tổng | 600 | 10 | 590 |

R1 có posted depreciation tháng 9 bằng 0 là kết quả đúng trong đề; không phải dấu hiệu vẫn là AuC. Cần thấy giá trị trên asset nhận và ngày/cấu hình trước khi kết luận.

### 12.5. Cầu nối chi phí nguồn

Tại 30/09:

~~~
630 = APC R1 360 + AuC 240 + chi phí không vốn hóa 30
~~~

Sau khấu hao tháng 10:

~~~
630 = NBV R1 350 + AuC 240
      + chi phí không vốn hóa 30
      + chi phí khấu hao 10
~~~

Tổng tài sản giảm từ 600 xuống 590 do khấu hao 10; không phải bị mất chi phí. Phần 30 không vốn hóa chưa từng được dùng làm APC trong phép tính đúng.

### 12.6. Phát sinh Nợ không phải số dư cuối

Bảng AuC sau chuyển phải xét:

~~~
AuC đầu kỳ trước khi nhận chi phí                     0
Tổng tăng vào AuC                                   600
Giá trị chuyển khỏi AuC                            (360)
Số dư AuC cuối                                     240
~~~

Báo cáo chỉ hiển thị cột phát sinh Nợ ban đầu 600 không chứng minh số dư còn là 600. Cần xem dòng credit/chuyển đi, thời điểm báo cáo, ledger/area và chỉ tiêu đang đọc.

Nếu sau update đúng phạm vi mà báo cáo số dư AuC vẫn 600, phải kiểm chứng từ chuyển đã thực sự ghi nhận hay chưa, report có lọc sai kỳ không và có đang đọc nhầm đối tượng không. Không xóa một dòng dữ liệu nguồn để ép tổng thành 240.

### 12.7. Bằng chứng và kết luận mẫu

Bốn nhóm bằng chứng cần giữ:

1. Hồ sơ xác nhận R1 sẵn sàng ngày 12/09 và R2 chưa đủ điều kiện.
2. Bảng chi phí nguồn và căn cứ phân bổ 360/240, kèm phần 30 không vốn hóa.
3. Master/settlement rule, log update và chứng từ giảm AuC, tăng asset R1.
4. Asset value date, depreciation parameters, bảng planned/posted và chứng từ khấu hao/G/L tháng 10.

Kết luận mẫu:

“Đã chuyển 360 triệu của R1 sang tài sản hoàn thành ngày hiệu lực 12/09, AuC còn 240 triệu cho R2. Tại 30/09, tổng APC là 600 triệu và chưa có khấu hao thông thường theo period control của đề. Đến 31/10, R1 đã posted depreciation 10 triệu; tổng NBV của R1 và AuC là 590 triệu. Chi phí không vốn hóa 30 triệu được theo dõi riêng.”

## 13. Bộ câu hỏi kết thúc một hồ sơ phân loại AuC

Trước khi xác nhận, người làm SAP Functional cần trả lời rõ:

| Câu hỏi | Bằng chứng phải chỉ ra được |
|---|---|
| Tài sản hoặc phần nào đã sẵn sàng? | Hạng mục và hồ sơ xác nhận, không chỉ phần trăm dự án |
| Giá trị nào đủ điều kiện ghi nhận? | Chi phí thực tế và quyết định phân loại |
| Giá trị đang nằm ở đâu tại ngày chốt? | WBS net, AuC và asset nhận, không cộng trùng |
| Đã chuyển thật hay chỉ có kế hoạch/rule? | Update log và chứng từ |
| Ngày nào điều khiển nghiệp vụ và khấu hao? | Asset value date, key, period control và kỳ bắt đầu |
| Số dư còn lại có hợp lý không? | Chi phí của phần chưa hoàn thành và việc phải làm tiếp |
| Khấu hao mới planned hay đã posted? | Giá trị theo kỳ, run và chứng từ G/L |
| Có đang so cùng valuation và loại tiền không? | Company code, ledger, area, currency type và currency |

Phân biệt AuC với tài sản đã sẵn sàng sử dụng đòi hỏi nối hồ sơ vật chất, quyết định kế toán và dấu vết SAP. Khi ba lớp này thống nhất, việc chuyển nguyên giá và khấu hao trở thành kết quả có thể giải thích và kiểm tra lại.
