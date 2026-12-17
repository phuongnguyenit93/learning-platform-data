# Tìm hoạt động cấu hình phù hợp và ghi lại giá trị chuẩn cùng ngoại lệ đã duyệt

Một yêu cầu nghiệp vụ hiếm khi có sẵn tên configuration activity chính xác. Người dùng nói “chặn hóa đơn trước khi đủ hồ sơ”, “đổi cách ghi nhận chi phí” hoặc “cho phép mua nhóm vật tư mới”; chuyên viên SAP Functional phải xác định quy tắc nào cần tác động, activity nào thực hiện quy tắc đó và những giá trị nào được phép thay đổi.

Tìm đúng activity mới là một nửa công việc. Nửa còn lại là ghi rõ nguồn chuẩn, giá trị hiện tại, giá trị được duyệt và bằng chứng sau thực hiện. Nếu gọi mọi giá trị đang thấy là “chuẩn SAP”, hoặc chỉ lưu ảnh sau thay đổi, nhóm dự án sẽ khó phân biệt nội dung SAP cung cấp với quyết định riêng của doanh nghiệp.

Bài học hướng dẫn cách làm trong SAP S/4HANA Cloud Public Edition, gắn với các quy trình FI, CO, MM, SD, PP và logistics. Công cụ truy cập phụ thuộc landscape và môi trường cấu hình thực tế. Các ID có trong ví dụ phải được đối chiếu tại release đang dùng; không dùng đường dẫn hoặc transaction của ECC như bằng chứng rằng cùng hoạt động được hỗ trợ trong Public Edition.

## 1. Chuyển lời mô tả nghiệp vụ thành câu hỏi cấu hình

Trước khi tìm màn hình, viết yêu cầu thành hành vi có thể quan sát. Một câu đủ rõ thường có bốn phần: điều kiện kích hoạt, đối tượng chịu tác động, kết quả mong muốn và phạm vi áp dụng.

Ví dụ: “Đối với các đơn bán trong phạm vi đã xác định, khi người có trách nhiệm đặt lý do chặn đã được duyệt, hệ thống không được tạo billing thuộc loại đã chỉ định cho tới khi lý do được gỡ theo quy trình.” Câu này rõ hơn “thêm chặn hóa đơn”, vì đã tách việc định nghĩa lý do, gán phạm vi xử lý và sử dụng trên chứng từ.

| Thông tin đầu vào | Câu hỏi cần trả lời | Tác dụng khi tìm activity |
|---|---|---|
| Quy trình | Mua hàng, bán hàng, sản xuất, kế toán hay logistics? | Chọn đúng khu vực nghiệp vụ |
| Điểm phát sinh | Lúc tạo đơn, nhận hàng, lập hóa đơn hay hạch toán? | Tránh nhầm quy tắc của bước khác |
| Đối tượng | Loại chứng từ, lý do, tài khoản, nhóm, tổ hợp tổ chức nào? | Xác định đối tượng cấu hình |
| Kết quả | Cho phép, cảnh báo, chặn, xác định hoặc phân bổ điều gì? | Phân biệt các activity tên gần giống |
| Phạm vi | Company code, plant, sales area, billing type hoặc khóa nào? | Xác định đúng dữ liệu cần đọc |
| Ngoại lệ | Trường hợp nào được khác chuẩn, ai đã chấp nhận? | Giới hạn thay đổi và ca hồi quy |

Đừng giả định một yêu cầu tương ứng một activity. Việc định nghĩa một mã và gán mã đó cho đối tượng sử dụng thường là các phần khác nhau. Ngược lại, nhiều yêu cầu có thể dùng chung một đối tượng cấu hình; phải nhận ra điều này để tránh sửa hai lần theo những quyết định mâu thuẫn.

Cũng cần loại trừ yêu cầu không thuộc business configuration: tạo material, thay giá của một đối tượng dữ liệu, mở rộng business partner, cấp quyền người dùng hoặc xử lý chứng từ sai. Chúng có thể cần công việc phối hợp nhưng không được giải quyết bằng việc chọn một activity có tên gần giống.

## 2. Dùng BDCQ và tài liệu quy trình làm cầu nối

Business Driven Configuration Questionnaire, viết tắt BDCQ, giúp thu thập giá trị cấu hình theo quy trình và lĩnh vực nghiệp vụ. SAP mô tả các nhóm thông tin L2, L3 dùng trong các giai đoạn chuẩn bị và Fit-to-Standard. Chọn câu hỏi liên quan quy trình đã đưa vào phạm vi, thay vì điền mọi dòng của tài liệu. Tham khảo [SAP Learning: Gathering Responses in the BDCQ](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition/gathering-responses-in-the-business-driven-configuration-questionnaire-bdcq_ea2e05ee-fcab-4367-9297-6749f3ff5f1e).

Dùng BDCQ như bản ánh xạ có ngữ cảnh, không coi nó là lệnh thực thi hoặc bằng chứng giá trị đã được nhập. Một câu trả lời “cần thêm lý do chặn” còn phải được cụ thể thành mã, mô tả, đối tượng sử dụng và điều kiện test.

SAP hướng dẫn đối chiếu Topic của BDCQ với Title trong CBC, SAP ID với ID trong CBC. Các activity có sẵn còn phụ thuộc scope và quốc gia/khu vực đã chọn. Xem [Defining Product-Specific Configuration Values and Transporting Business Configuration](https://learning.sap.com/courses/configuring-sap-s4hana-cloud-public-edition-with-sap-central-business-configuration/defining-product-specific-configuration-values-and-transporting-business-configuration_f21ef934-33bb-4639-870b-85ef77baddf8).

Nếu yêu cầu phát hiện trong Fit-to-Standard khác với hành vi được cung cấp, cần có bản ghi yêu cầu riêng, gắn với quy trình và quyết định xử lý. SAP minh họa việc ghi nhận yêu cầu trong SAP Cloud ALM tại [Conducting Fit-to-Standard Workshops](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition/conducting-fit-to-standard-workshops_d2850fb4-a4e5-4e36-a366-de35b309a550).

Một chuỗi truy vết nên đọc được như sau:

    Yêu cầu nghiệp vụ
        → quy trình và bước bị tác động
        → câu hỏi/giá trị trong BDCQ hoặc hồ sơ tương đương
        → activity được xác nhận
        → khóa và trường cụ thể
        → giá trị chuẩn, hiện tại, được duyệt
        → thay đổi thực hiện và bằng chứng kiểm thử

Tên cột của mẫu nội bộ có thể khác. Điều cần giữ là người tiếp nhận biết vì sao activity đó được chọn và quyết định nào cho phép giá trị đích.

## 3. Tìm activity theo thứ tự có thể kiểm tra

### 3.1. Xác nhận môi trường trước khi tìm

Ghi đúng Public Edition, release, landscape 2SL/3SL, môi trường cấu hình, workspace và system/tenant. Tên một activity trong tài liệu cũ hoặc ở hệ khác chỉ là đầu mối tìm kiếm, chưa phải kết luận áp dụng.

Trong CBC, xem khu vực nghiệp vụ, tên và ID activity ở đúng scope. Trong 3SL, Implementation Activities hỗ trợ tìm theo mô tả, Activity ID, tên configuration object, bảng cấu hình hoặc application component. Khả năng thực thi còn phụ thuộc môi trường. Tham khảo [SAP Help: Implementation Activities](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b249d650b15e4b3d9fc2077ee921abd0/fe4686281202408aae726952988d9c51.html).

Không mở thẳng một link cũ rồi mặc định đúng tenant. Khi điều hướng mở màn hình khác, xác nhận hệ và tenant hiện tại trước khi nhập giá trị.

### 3.2. Tìm bằng đối tượng nghiệp vụ rồi thu hẹp bằng ID

Bắt đầu bằng từ mô tả đối tượng và hành vi, chẳng hạn “billing block”, thay vì tìm bằng một thuật ngữ quá rộng như “invoice”. Nếu có ID từ BDCQ hoặc tài liệu SAP liên quan, dùng ID để xác nhận chính xác.

Tên hiển thị có thể khác giữa ngôn ngữ và tài liệu. ID giúp giảm nhầm, nhưng vẫn phải kiểm tra nội dung trợ giúp, scope và chức năng. Không tự bịa ID khi không tìm thấy; ghi trạng thái “chưa xác nhận activity” và tiếp tục xác minh.

Nếu nhiều kết quả gần giống, lập bảng ngắn:

| Ứng viên | Activity tác động điều gì? | Có đáp ứng hành vi cần không? | Vai trò trong giải pháp |
|---|---|---|---|
| Định nghĩa mã/lý do | Danh mục các giá trị được sử dụng | Chỉ tạo giá trị, có thể chưa kích hoạt hành vi | Điều kiện nền |
| Gán mã cho loại đối tượng | Quan hệ giữa giá trị với đối tượng áp dụng | Có thể quyết định nơi quy tắc có hiệu lực | Phần áp dụng |
| Thiết lập mặc định hoặc quy tắc tự động | Cách hệ thống đặt giá trị | Cần nếu yêu cầu tự động hóa | Phần riêng cần kiểm tra |
| App nghiệp vụ | Giá trị trên từng chứng từ | Không thay định nghĩa hoặc gán cấu hình | Thao tác vận hành |

### 3.3. Đọc Configuration Help trước khi kết luận

Configuration Help và trợ giúp trường giúp xác định ý nghĩa, khóa, hạn chế và phụ thuộc. SAP chỉ rõ điểm truy cập Configuration Help khi làm việc với activity tại [Defining Product-Specific Configuration Values](https://learning.sap.com/courses/configuring-sap-s4hana-cloud-public-edition-with-sap-central-business-configuration/defining-product-specific-configuration-values-and-transporting-business-configuration_f21ef934-33bb-4639-870b-85ef77baddf8).

Trước khi chọn, phải trả lời:

- Activity này định nghĩa, gán, điều khiển hay chỉ hiển thị?
- Khóa thực tế gồm những trường nào?
- Giá trị có dùng chung cho nhiều đơn vị/quy trình không?
- Có activity liên quan cần làm trước hoặc cùng lúc không?
- Có được thêm/sửa theo namespace và cơ chế hỗ trợ không?
- Thay đổi được chuyển hay phải duy trì riêng từng hệ?
- Ca nào chứng minh đúng tác dụng của activity?

Mức “Mandatory”, “Recommended” hoặc “Optional” hỗ trợ điều phối nhưng không thay phân tích yêu cầu. Một activity Optional vẫn có thể cần cho ngoại lệ cụ thể; Recommended không bắt buộc sửa mọi giá trị chuẩn.

### 3.4. Khi không tìm thấy, kiểm tra nguyên nhân thay vì đoán

Các nguyên nhân gồm scope/localization, release, bộ lọc, môi trường cấu hình, quyền hoặc yêu cầu thực chất thuộc dữ liệu/extension. Phải thu thập tên/ID dự kiến, nguồn tham chiếu, điều kiện áp dụng và thông báo cụ thể.

Không thêm scope, thay role rộng hoặc tìm cách sửa bảng chỉ để tạo một kết quả tìm kiếm. Nếu Public Edition không cung cấp cấu hình được hỗ trợ cho hành vi mong muốn, ghi rõ khoảng trống cần đánh giá phương án; không kết luận rằng activity on-premise tương tự đương nhiên dùng được.

## 4. Phân biệt bốn lớp giá trị

Tài liệu cấu hình nên tách bốn lớp dưới đây:

| Lớp | Định nghĩa trong hồ sơ | Nguồn bằng chứng |
|---|---|---|
| Chuẩn tham chiếu | Nội dung SAP cung cấp hoặc baseline chuẩn được xác định cho đúng ngữ cảnh | Tài liệu/nội dung tham chiếu có version và phạm vi |
| Giá trị hiện tại | Giá trị thực tế đọc ở tenant cụ thể trước thay đổi | Readback, trích xuất hoặc ảnh có khóa |
| Giá trị được duyệt | Trạng thái đích đã được người có trách nhiệm chấp nhận | Quyết định gắn yêu cầu và phiên bản |
| Giá trị sau thực hiện | Giá trị thực tế đã lưu hoặc nhận tại đích | Readback và test của phiên bản thực hiện |

Baseline là mốc đối chiếu được xác định rõ, không phải một lời khẳng định rằng mọi hệ SAP đều có cùng giá trị. Chuẩn tham chiếu còn phụ thuộc scope, localization, nội dung được kích hoạt và phiên bản.

Giá trị đang thấy trong tenant có thể là nội dung chuẩn, thay đổi từ trước hoặc dữ liệu do dự án tạo. Khi chưa xác nhận nguồn gốc, ghi “giá trị hiện tại, chưa xác định nguồn chuẩn”, không nâng nó thành “SAP default”.

Starter dùng để minh họa quy trình có demo data và cấu hình phục vụ kịch bản chuẩn. SAP khuyến nghị giữ các giá trị hỗ trợ kịch bản demo tương ứng khi chuẩn bị Fit-to-Standard; đó không phải lý do sao chép mọi mã của Starter vào triển khai khách hàng. Xem [Deploying Content in the Starter System with CBC](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition/deploying-content-in-the-sap-s-4hana-cloud-starter-system-with-sap-central-business-configuration_e857f993-d673-40d1-b4f2-8840bad28120).

Không phải activity nào cũng có sẵn dòng mặc định. Chẳng hạn, SAP KBA cho biết Maintain Billing Profile, ID 103637, không có default entries theo thiết kế được mô tả. Do vậy, “bảng rỗng” không tự chứng minh lỗi activation. Xem [SAP KBA 3633374: Missing entries in Maintain Billing Profile](https://userapps.support.sap.com/sap/support/knowledge/en/3633374).

Nếu chưa có dòng, ghi “không tồn tại dòng với khóa…”; đừng ghi đơn giản “trống”. Phải phân biệt một trường để trắng trong dòng có tồn tại với việc cả dòng chưa tồn tại. Hai trạng thái có thể tạo hành vi khác nhau.

## 5. Ghi baseline đủ để tái đối chiếu

Một ảnh màn hình chỉ có mô tả mà không có khóa không đủ để xác định dòng cấu hình. Bản ghi baseline cần đủ dữ kiện để người khác tìm lại đúng đối tượng, đúng phạm vi và đúng thời điểm.

| Thành phần | Nội dung tối thiểu |
|---|---|
| Ngữ cảnh | Edition, release, hệ/tenant, workspace nếu liên quan |
| Quy trình | Tên/mã quy trình và bước bị tác động |
| Activity | Tên, ID thực tế và nguồn đã đối chiếu |
| Đối tượng/khóa | Toàn bộ tổ hợp khóa cần thiết |
| Trường/giá trị | Mã kỹ thuật hoặc nhãn rõ nghĩa, giá trị, đơn vị |
| Trạng thái dòng | Tồn tại, không tồn tại, thêm, sửa hoặc xóa có chủ đích |
| Nguồn chuẩn | Tài liệu/nội dung tham chiếu, phiên bản, phạm vi |
| Giá trị hiện tại | Giá trị đọc trước thay đổi và thời điểm |
| Quyết định | Giữ chuẩn hay ngoại lệ, người chịu trách nhiệm, ngày và tham chiếu |
| Kiểm chứng | Readback, case test và kết quả cần đạt |

Nếu activity có mô tả nhiều ngôn ngữ, ghi mã và ngôn ngữ của phần text đang so sánh. Khác bản dịch không nhất thiết là khác quy tắc xử lý. Ngược lại, đổi mô tả một mã có thể làm người dùng hiểu khác dù hành vi kỹ thuật không đổi.

Với số tiền, tỷ lệ, ngày hoặc khoảng giá trị, phải ghi đơn vị, tiền tệ, cách hiểu ngưỡng và điều kiện hiệu lực mà đối tượng hỗ trợ. “2” không thể thay cho “2%” hoặc “2 VND”. Nếu giá trị có dấu phân cách theo locale, lưu cách hiểu số rõ ràng để tránh đọc 1.000 thành một đơn vị thay vì một nghìn.

Không tự thêm sales organization, plant hoặc company code vào khóa nếu activity không có trường đó. Có thể ghi phạm vi nghiệp vụ dự kiến ở cột riêng, nhưng phải phân biệt với phạm vi mà cấu hình thực sự áp dụng. Đây là điểm quan trọng khi một định nghĩa được dùng chung toàn hệ.

Nếu giữ chuẩn, vẫn có bản ghi quyết định: “giữ giá trị đã xác nhận từ nguồn X, không phát sinh thay đổi”. Người học không cần sửa cấu hình để chứng minh đã thực hiện phân tích.

## 6. Ghi ngoại lệ đã duyệt thành một quyết định có giới hạn

Ngoại lệ là quyết định khác baseline được chấp nhận cho một nhu cầu cụ thể. Không phải mọi giá trị khác chuẩn đều là lỗi; cũng không phải mọi ý kiến trong workshop đều đã trở thành quyết định được phép triển khai.

Bản ghi ngoại lệ cần trả lời:

1. Khác baseline ở điểm nào, tại khóa/trường nào?
2. Lý do nghiệp vụ là gì và vì sao hành vi chuẩn chưa đáp ứng?
3. Phạm vi áp dụng, phạm vi không áp dụng và các phụ thuộc là gì?
4. Ai có trách nhiệm chấp nhận quyết định, tham chiếu nào chứng minh?
5. Cách thực hiện có được Public Edition hỗ trợ không?
6. Test nào chứng minh ngoại lệ và test nào bảo vệ phần giữ chuẩn?
7. Có điều kiện xem xét lại sau thời hạn, thay đổi nghiệp vụ hoặc nâng cấp không?

Trạng thái có thể là “đề xuất”, “đang phân tích”, “đã duyệt”, “đã thực hiện”, “đã kiểm chứng”, “đã thay thế” theo quy trình dự án. Các nhãn chỉ là mẫu tổ chức; không khẳng định đây là workflow bắt buộc của SAP.

Một quyết định được duyệt không cấp khả năng kỹ thuật vượt giới hạn sản phẩm. Ví dụ, SAP mô tả namespace hạn chế trong activity Define Identification Category: trường hợp đó yêu cầu mã khách hàng Y/Z theo hướng dẫn. Không thể dùng một phê duyệt nghiệp vụ để sửa tùy ý nội dung SAP bảo vệ. Xem [SAP KBA 3690387 về namespace của Identification Category](https://userapps.support.sap.com/sap/support/knowledge/en/3690387).

Không khái quát quy tắc namespace của ví dụ này cho mọi activity. Đọc quy tắc đúng đối tượng trước khi chọn mã; nếu một mã bị từ chối, xử lý theo hạn chế thực tế thay vì cố ghi đè.

Tách ngoại lệ được duyệt với sai lệch không giải thích được. Nếu tenant hiện tại khác baseline nhưng không có quyết định, ghi “cần xác minh nguồn gốc”; không tự hợp thức hóa bằng cách cập nhật tài liệu thành chuẩn mới.

## 7. Thiết kế hồ sơ với hai bảng liên kết

Một bảng activity cho biết đi đâu; một bảng giá trị/quyết định cho biết làm gì và vì sao. Cách tách này hữu ích khi một activity có nhiều dòng, hoặc một ngoại lệ cần nhiều activity.

Bảng ánh xạ activity:

| Mã hồ sơ | Yêu cầu | Activity/ID | Chức năng đã xác nhận | Phụ thuộc | Kết luận |
|---|---|---|---|---|---|
| MAP-01 | Hành vi cần đạt | Tên và ID thực tế | Định nghĩa/gán/quy tắc | Activity khác, dữ liệu, quyền | Dùng/không dùng/chưa đủ thông tin |

Bảng giá trị và quyết định:

| Quyết định | Activity + khóa | Chuẩn tham chiếu | Hiện tại | Đích đã duyệt | Cách xử lý | Test |
|---|---|---|---|---|---|---|
| DEC-01 | Tổ hợp xác định dòng | Giá trị hoặc không có dòng, kèm nguồn | Giá trị đọc ở tenant | Giá trị cùng phạm vi được duyệt | Giữ/thêm/sửa/xóa | Case và kết quả dự kiến |

Mã MAP-01 và DEC-01 là định danh tài liệu nội bộ, không phải ID SAP. Trong hồ sơ thật, dùng quy ước nhất quán của dự án và liên kết tới đúng phiên bản quyết định.

Không dùng các từ “mới”, “cũ”, “theo trao đổi” làm giá trị duy nhất. Không ghi “như chuẩn” nếu không có nguồn và mốc đối chiếu. Nếu cùng giá trị nhưng khác phạm vi hoặc khác loại đối tượng, phải có các dòng riêng đủ rõ.

Với thay đổi nhiều phân hệ, ghi liên kết qua cùng yêu cầu nghiệp vụ. FI cần thấy ảnh hưởng tài khoản và thời điểm ghi nhận; CO cần thấy đối tượng chi phí; MM/SD/PP/logistics cần thấy điều kiện chứng từ và luồng hàng. Không buộc các nhóm dùng chung một cột “ghi chú” để chứa mọi quyết định.

## 8. Ví dụ đầy đủ: bổ sung lý do chặn billing

### 8.1. Yêu cầu và dữ kiện được cung cấp

Tình huống học tập sử dụng Public Edition 3SL. Các mã yêu cầu và mã nghiệp vụ dưới đây là minh họa; trước khi làm thật phải kiểm tra scope, release, namespace và dữ liệu của tenant.

Doanh nghiệp có quy trình bán hàng theo đơn. Với một nhóm đơn cần kiểm tra hồ sơ giao hàng, quyết định EX-SD-014 đã được chủ quy trình và người chịu trách nhiệm FI chấp nhận: người vận hành đặt lý do chặn Z9 lên đơn thuộc phạm vi; billing type F2 của ca phải bị chặn khi lý do đó còn hiệu lực; sau khi kiểm tra hồ sơ, người có quyền gỡ lý do và tiếp tục billing.

Giả định riêng của ca:

- F2 tồn tại và được phép sử dụng trong quy trình được chọn.
- Mã Z9 chưa có tại tenant nguồn và được phép tạo theo quy tắc đối tượng đã kiểm tra.
- Nguồn tham chiếu REF-SD-01 đúng release/scope không có dòng Z9 hoặc quan hệ F2–Z9.
- Những lý do và quan hệ hiện hữu ngoài Z9 được giữ nguyên.
- Quy trình chỉ yêu cầu đặt/gỡ thủ công theo vai trò được phân công; không có yêu cầu tự động gán Z9.
- “Nhóm đơn cần kiểm tra hồ sơ” là phạm vi nghiệp vụ được quản lý. Không giả định định nghĩa lý do tự hạn chế theo sales organization.

Các mã REF-SD-01 và EX-SD-014 là nhãn hồ sơ giả định, không phải tài liệu SAP công bố hay phê duyệt thực tế. Bài không khẳng định Z9 hoặc các mô tả này là giá trị SAP mặc định.

### 8.2. Tìm đúng cặp activity

SAP KBA mô tả activity định nghĩa lý do billing block, ID 102358, và activity Assign Blocking Reasons to Billing Types, ID 102401. Cần cả phần định nghĩa và quan hệ sử dụng cho hành vi được nêu; tên hiển thị có thể khác nhẹ theo tài liệu/ngôn ngữ. Tham khảo [SAP KBA 3673140 về cấu hình billing block trong sales order](https://userapps.support.sap.com/sap/support/knowledge/en/3673140).

Bản ánh xạ của ca:

| Mã | Activity | Vai trò | Kết luận cho EX-SD-014 |
|---|---|---|---|
| MAP-SD-01 | Định nghĩa lý do chặn billing, ID 102358 | Tạo mã và mô tả được sử dụng | Cần thêm Z9 nếu các điều kiện đã xác nhận |
| MAP-SD-02 | Assign Blocking Reasons to Billing Types, ID 102401 | Gán lý do với billing type liên quan | Cần quan hệ F2–Z9 của ca |
| OPS-SD-01 | Thao tác trên sales order được hỗ trợ | Đặt/gỡ lý do trên chứng từ | Việc vận hành, không thay hai activity trên |
| TEST-SD-01 | Kịch bản billing | Chứng minh chặn và tiếp tục sau gỡ | Bắt buộc để kết luận hành vi của ngoại lệ |

Không chọn activity chỉ vì có chữ “block”. Delivery block, billing block và chặn hạch toán FI là các mục tiêu khác nhau. Phải xác định hệ thống đang được yêu cầu dừng ở bước nào.

SAP cũng ghi nhận trường hợp đơn có billing block nhưng vẫn lập được billing do thiếu hoặc sai quan hệ với billing type ở 102401. Điều này cho thấy mã hiển thị trên chứng từ chưa đủ chứng minh chặn đã hoạt động. Xem [SAP KBA 2991828: Billing document completed despite billing block](https://userapps.support.sap.com/sap/support/knowledge/en/2991828).

### 8.3. Ghi giá trị chuẩn, hiện tại và ngoại lệ

| Activity + khóa của ca | Chuẩn tham chiếu REF-SD-01 | Hiện tại tại Development trước đổi | Đích đã duyệt EX-SD-014 |
|---|---|---|---|
| 102358, mã Z9 | Không tồn tại dòng Z9 trong phạm vi đã đối chiếu | Không tồn tại Z9, đã kiểm tra đúng bộ lọc | Thêm Z9, mô tả “Kiểm tra hồ sơ giao hàng” theo ngôn ngữ đã thống nhất |
| 102401, tổ hợp F2–Z9 | Không tồn tại quan hệ này | Không tồn tại F2–Z9 | Thêm quan hệ cho billing type F2 của ca |
| Các dòng hiện hữu ngoài phạm vi | Giữ nội dung tham chiếu được chấp nhận | Có danh sách đọc trước thay đổi | Không sửa/xóa ngoài Z9 và quan hệ được duyệt |

Đối với dòng thứ ba, trong triển khai thật cần danh sách hoặc bản đối chiếu có thể kiểm tra, không để cụm “các dòng khác” làm bằng chứng duy nhất. Bảng rút gọn chỉ trình bày phạm vi của tình huống.

Việc không có Z9 là một trạng thái baseline xác định, không phải thiếu sót cần lấp theo suy đoán. Ngoại lệ ở đây là bổ sung giá trị riêng, không đổi tên một mã chuẩn đang được quy trình khác dùng.

Phạm vi kỹ thuật của quan hệ cần đọc đúng từ activity. Nếu khóa gán chỉ gồm billing type và lý do, việc ghi “chỉ áp dụng cho nhóm sales area A” trong quyết định không tự tạo ra điều kiện đó trong cấu hình. Nhóm phải thiết kế cách đặt Z9 đúng phạm vi; nếu cần kiểm soát tự động hoặc giới hạn chặt, phải phân tích phần bổ sung thay vì tuyên bố hai activity đã đáp ứng.

### 8.4. Ghi nhận sau thực hiện

Ở tenant cấu hình nguồn, người thực hiện Save và đọc lại mã Z9 cùng quan hệ F2–Z9. Hồ sơ ghi rõ giá trị sau thực hiện, người làm, thời điểm và thông tin ghi nhận thay đổi theo cơ chế transport thực tế.

Sau khi nội dung tới Test, đọc lại đúng hai phần tại Test trước khi chạy ca. Không dùng ảnh nguồn hoặc Completed trong CBC làm bằng chứng rằng Test đã có đủ cả định nghĩa và gán.

Nếu chỉ thấy Z9 nhưng không thấy F2–Z9, ngoại lệ chưa đủ điều kiện nghiệm thu. Nếu có cả hai nhưng Test dùng billing type khác F2, ca chưa kích hoạt đúng cấu hình đã duyệt. Nếu đơn không được đặt Z9, billing thành công không phản ánh tác dụng của ngoại lệ.

### 8.5. Thiết kế bộ test có giá trị phân biệt

Dữ liệu chung: một đơn thử có 2 đơn vị, đơn giá 750.000 VND, tổng giá bán 1.500.000 VND. Bỏ qua thuế, ngoại tệ, phụ phí và chiết khấu. Các điều kiện khác để lập billing đã được chuẩn bị hợp lệ.

| Ca | Đầu vào và thao tác | Kết quả mong đợi |
|---|---|---|
| T1 — Có chặn đúng phạm vi | Đơn thuộc ca, đặt Z9, thử billing F2 theo luồng đã chọn | Không tạo được billing của phần đang bị chặn; lưu thông báo và trạng thái |
| T2 — Gỡ chặn đúng quy trình | Sau T1, người có quyền gỡ Z9 và lập billing F2 | Billing hợp lệ 1.500.000 VND theo giả định; đối chiếu FI khi đủ điều kiện ghi nhận |
| T3 — Phần giữ chuẩn | Đơn tương đương không đặt Z9, các điều kiện khác hợp lệ | Billing tiếp tục theo hành vi chuẩn đã được chấp nhận |
| T4 — Quan hệ cần thiết | Đối chiếu cả 102358 và 102401 tại Test | Có đúng mã, mô tả và F2–Z9; không chỉ có danh mục |
| T5 — Phạm vi sử dụng | Kiểm tra người vận hành không tự áp Z9 ngoài phạm vi đã thống nhất | Bằng chứng tuân thủ quy trình hoặc ghi nhận nhu cầu kiểm soát bổ sung |

T5 không chứng minh hệ thống tự ngăn mọi trường hợp đặt Z9 ngoài phạm vi. Nếu tiêu chí chấp nhận yêu cầu chặn kỹ thuật hành động đó, cần giải pháp và test riêng. Phân biệt kiểm soát bằng quy trình với kiểm soát do hệ thống thực hiện.

Ở T1, không có billing không có nghĩa mọi chứng từ trước đó hoặc mọi bút toán khác đều chưa phát sinh. Phải ghi rõ bước kiểm tra; việc giao hàng/xuất kho có thể thuộc diễn biến khác của luồng. Với T2, chỉ kết luận FI khi đã kiểm tra chứng từ kế toán liên quan và điều kiện posting của ca, không suy từ việc số billing đã được cấp.

Giữ số đơn, billing type, trạng thái chặn, thời điểm thao tác, user test và các tham chiếu chứng từ. Bộ test phải giúp phân biệt cấu hình thiếu, dữ liệu chưa đủ và thao tác chưa đúng quy trình.

## 9. Áp dụng phương pháp cho các phân hệ khác

Cách tìm activity và ghi baseline không phụ thuộc riêng ví dụ SD. Tuy nhiên, khóa, dữ liệu và bằng chứng phải được thiết kế theo đối tượng.

| Phạm vi | Điều cần tìm và xác nhận | Baseline/ngoại lệ cần ghi | Kiểm chứng thích hợp |
|---|---|---|---|
| FI | Quy tắc hạch toán, loại đối tượng, quan hệ được hỗ trợ | Tài khoản, tham số, phạm vi và nguồn chuẩn | Chứng từ, kỳ, số tiền, tài khoản |
| CO | Quy tắc hoặc quan hệ phân bổ/tập hợp chi phí | Đối tượng, chu kỳ/tham số thực tế, hiệu lực nếu có | Nơi nhận chi phí, tổng phân bổ, đối chiếu |
| MM | Quy tắc mua, nhận hàng, kiểm tra hóa đơn hoặc xác định tài khoản | Tổ hợp khóa và tham số chi phối giao dịch | PO, nhập kho, invoice, MM–FI |
| SD | Định nghĩa, gán và hành vi tại sales/billing | Mã, quan hệ, đối tượng áp dụng | Đơn, giao, billing, FI |
| PP | Quy tắc lệnh/sản xuất thuộc scope | Plant, loại đối tượng, tham số và phụ thuộc | Lệnh, xuất/nhập vật tư, xác nhận, chi phí |
| Logistics | Quy tắc luồng hàng hoặc xử lý kho được hỗ trợ | Phạm vi kho/tổ chức và điều kiện chọn | Chứng từ hàng, tồn và trạng thái |

Không gán sẵn một ID cho “mọi cấu hình MM” hoặc “mọi quy tắc PP”. Xuất phát từ bước nghiệp vụ rồi xác định activity có chức năng tương ứng.

Đối với FI/CO, phân biệt thiết lập với dữ liệu chủ như account hoặc cost center và điều kiện sử dụng của chúng. Đối với MM/PP/logistics, phân biệt định nghĩa quy tắc với việc product được mở rộng đúng plant/kho. Với SD, phân biệt danh mục lý do, quan hệ áp dụng và giá trị trên chứng từ như ví dụ trên.

Khi cần một ngoại lệ theo đơn vị tổ chức mà activity chỉ có phạm vi chung, phải làm rõ khoảng cách giữa yêu cầu và khả năng cấu hình. Không đặt tên mã chứa plant hoặc sales area rồi cho rằng tên đó tạo ra giới hạn kỹ thuật.

## 10. Lưu bằng chứng theo khả năng công cụ thực tế

Implementation Activities có thể hỗ trợ so sánh nội dung giữa hệ, xem change log và các chức năng hỗ trợ khác. SAP lưu ý không phải mọi activity đều có đủ tính năng như log, download/upload hoặc comparison. Không yêu cầu người thực hiện cung cấp một chức năng không được đối tượng hỗ trợ. Xem [SAP Help: Implementation Activities — Key Features](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b249d650b15e4b3d9fc2077ee921abd0/fe4686281202408aae726952988d9c51.html).

Chọn bằng chứng phù hợp:

- Readback đủ khóa và trường quan trọng ở đúng tenant.
- Trích xuất hoặc so sánh được công cụ hỗ trợ, kèm phạm vi bộ lọc.
- Change log nếu có, liên kết người/thời điểm với nội dung thay đổi.
- Ảnh màn hình để bổ sung ngữ cảnh, có ID/activity và phần khóa cần thiết.
- Kết quả test với chứng từ và điều kiện đầu vào.

Change log cho biết thay đổi được ghi nhận theo khả năng của đối tượng; nó không tự chứng minh ngoại lệ đã được duyệt hoặc quy trình chạy đúng. Ảnh sau thay đổi không thay baseline trước thay đổi. So sánh Development với Test cũng không mặc định là so sánh với nội dung SAP chuẩn.

Nếu không có tính năng trích xuất, có thể ghi bảng readback có người xác nhận theo quy trình dự án. Nêu cách thu thập để người đánh giá biết giới hạn bằng chứng, thay vì viết “đã so sánh tự động” khi chỉ xem thủ công.

Trạng thái Completed trong CBC là tiến độ hoạt động; phải Save trong activity để thực hiện cấu hình. SAP nêu sự khác biệt này tại [CBC User Guide: Performing Configuration Activities](https://help.sap.com/doc/c38e987da8cf471f8888d703938f2ef1/SHIP3.0/en-US/SAPCentralBusinessConfiguration_ProjectExperience_en-US.pdf#page=85).

Báo cáo nên tách các trạng thái: activity đã xác nhận, quyết định đã duyệt, giá trị đã lưu tại nguồn, đã đọc tại Test và test đã đạt. Tránh gộp tất cả thành một ô “Done”.

## 11. Quản lý thay đổi của baseline và ngoại lệ

Nội dung tham chiếu có phiên bản. Khi có nâng cấp, mở rộng scope hoặc thay đổi quyết định nghiệp vụ, cần xem lại các dòng bị tác động. Không tự đổi tên baseline cũ thành phiên bản mới nếu chưa đối chiếu.

Bản ghi ngoại lệ nên có lịch sử: phiên bản quyết định, phần thay đổi, lý do thay thế và bằng chứng test liên quan. Nếu EX-02 thay EX-01, giữ mối liên kết; không xóa mọi dấu vết của quyết định trước vì các chứng từ hoặc báo cáo cũ có thể cần giải thích.

Một sự cố cụ thể của release cũ không chứng minh mọi nâng cấp đều ghi đè mọi cấu hình. Nếu tham khảo KBA lịch sử, ghi đúng phạm vi release và dùng nó như đầu mối điều tra. Không lấy một workaround của phiên bản khác làm bước mặc định trong quy trình hiện tại.

Khi phát hiện giá trị hiện tại khác cả chuẩn lẫn ngoại lệ được duyệt, xử lý như một sai lệch cần phân tích:

1. Xác nhận đúng tenant, khóa, ngôn ngữ và bộ lọc.
2. Kiểm tra quyết định mới hơn hoặc thay đổi cùng đối tượng.
3. Xem bằng chứng thực hiện và chuyển nội dung.
4. Xác định có phải thay đổi local hoặc dữ liệu khác được hiểu nhầm.
5. Đánh giá tác động nghiệp vụ rồi xác định cách sửa.
6. Cập nhật hồ sơ bằng kết quả đã xác nhận.

Không nhập lại một ảnh baseline cũ để “đưa về chuẩn” trước khi đánh giá các thay đổi hợp lệ xảy ra sau ảnh đó. Khôi phục cấu hình cũng không tự đảo các giao dịch đã phát sinh theo giá trị khác.

## 12. Các lỗi thường gặp và cách sửa hồ sơ

| Lỗi | Vì sao kết luận không đủ | Cách sửa |
|---|---|---|
| Chọn activity vì tên gần giống | Có thể tác động sai bước hoặc sai đối tượng | Đọc help, xác định hành vi và phụ thuộc |
| Có một ID nhưng không ghi release/scope | Không biết tài liệu có áp dụng không | Ghi ngữ cảnh và xác nhận tại tenant |
| Gọi mọi giá trị ở Development là SAP standard | Tenant có thể đã được tùy chỉnh | Tách nguồn chuẩn với giá trị hiện tại |
| Ghi “trống” cho mọi trường hợp | Không phân biệt thiếu dòng với trường để trắng | Ghi trạng thái dòng và khóa |
| Ngoại lệ chỉ ghi “đã duyệt” | Thiếu nội dung, phạm vi và phiên bản quyết định | Liên kết quyết định cụ thể |
| Chỉ thêm danh mục, quên quan hệ gán | Mã tồn tại nhưng hành vi chưa hiệu lực | Tìm đủ chuỗi activity liên quan |
| Ghi phạm vi nghiệp vụ như khóa kỹ thuật | Tưởng cấu hình tự giới hạn theo đơn vị | Tách hai phạm vi và đánh giá kiểm soát |
| Test bằng dữ liệu không kích hoạt quy tắc | Thành công không chứng minh cấu hình mới | Thiết kế ca phân biệt nhánh có/không có |
| Chụp ảnh sau rồi bỏ baseline | Không giải thích được thay đổi | Giữ bằng chứng trước/sau và nguồn |
| Cập nhật tài liệu để che sai lệch | Mất khả năng phân biệt quyết định với lỗi | Phân tích và ghi sai lệch riêng |

Tài liệu tốt không cần chứa mọi màn hình của một dự án. Nó cần đủ thông tin để người khác tìm lại đúng activity, xác nhận giá trị và hiểu lý do ngoại lệ mà không phải hỏi lại người đã làm.

## 13. Bài tập thực hành độc lập

### Đề bài

Một dự án Public Edition 3SL có yêu cầu REQ-SD-026: bổ sung lý do Z8 để người vận hành chặn billing F2 trong một nhóm đơn đã xác định. Quyết định EX-SD-026 phiên bản 1 đã duyệt việc thêm lý do và quan hệ cần thiết; chưa duyệt tự động gán lý do và chưa duyệt thay đổi hành vi của các loại billing khác.

Dữ kiện:

- BDCQ dẫn tới activity định nghĩa lý do billing block, ID 102358.
- Tài liệu SAP liên quan nêu thêm activity Assign Blocking Reasons to Billing Types, ID 102401.
- Nguồn chuẩn được dự án xác nhận cho đúng scope/release không có Z8 hoặc F2–Z8.
- Tenant Development hiện đã có mã B1 từ một đợt triển khai trước, nhưng chưa xác định nguồn gốc. Không có Z8.
- Người thực hiện thêm Z8 với mô tả “Kiểm tra hồ sơ” ở 102358, chưa tạo quan hệ F2–Z8.
- Người đó ghi “SAP standard trước đổi: B1; ngoại lệ sau đổi: Z8”, không ghi khóa, tenant hoặc tham chiếu quyết định.
- CBC được đánh dấu Completed.
- Test hiện có mã Z8. Một đơn không đặt Z8 lập billing F2 thành công 2.400.000 VND; nhóm muốn kết luận ngoại lệ đã đạt.

Hãy thực hiện trên giấy:

1. Lập bảng ánh xạ activity đủ cho yêu cầu, phân biệt phần định nghĩa, phần gán và thao tác chứng từ.
2. Sửa cách ghi chuẩn tham chiếu, giá trị hiện tại và đích đã duyệt.
3. Xác định thông tin còn thiếu để bàn giao.
4. Giải thích vì sao ca test hiện tại không đủ.
5. Lập tối thiểu ba ca test có thể phân biệt tác dụng của ngoại lệ với phần giữ chuẩn.
6. Viết trạng thái đúng của REQ-SD-026 tại thời điểm được mô tả.

Bài phụ độc lập: một activity được tìm thấy đúng ID nhưng không có dòng mặc định. Người dùng muốn tự sao chép toàn bộ dữ liệu demo từ Starter vì cho rằng triển khai lỗi. Hãy nêu các bước kiểm tra trước khi kết luận và cách ghi baseline khi thực sự không có dòng chuẩn.

### Gợi ý tự đối chiếu

Bảng ánh xạ phải có 102358, 102401 và bước đặt/gỡ Z8 trên chứng từ theo quy trình. Nếu yêu cầu chỉ duyệt thao tác thủ công, không thêm kết luận đã có tự động gán.

Chuẩn tham chiếu của ca là không có Z8 và F2–Z8 theo nguồn được xác nhận; hiện tại có B1 nhưng nguồn gốc chưa rõ. Không gọi B1 là chuẩn SAP. Việc thêm Z8 không tự chứng minh đã có quan hệ F2–Z8, cũng không thay đổi kết luận về B1.

Hồ sơ cần edition/release, scope, hệ/tenant, activity, toàn bộ khóa, mô tả/ngôn ngữ, nguồn baseline, phiên bản EX-SD-026, người thực hiện, trạng thái Save/readback, thông tin chuyển và case test. Giá trị Test có Z8 mới chỉ chứng minh phần danh mục đã thấy; vẫn cần đọc quan hệ gán.

Đơn không đặt Z8 không kích hoạt ngoại lệ. Kết quả 2.400.000 VND có thể dùng làm dữ liệu của ca giữ chuẩn, chưa là bằng chứng chặn hoạt động. Ca cần có Z8 trên đúng chứng từ và billing type; sau đó xác nhận billing bị chặn, người có quyền gỡ lý do và billing tiếp tục đúng giá trị. Thêm ca không đặt Z8 để bảo vệ hành vi bình thường; đánh giá riêng nếu có yêu cầu hạn chế phạm vi kỹ thuật.

Trạng thái phù hợp: “đã thêm định nghĩa Z8 và thấy tại Test; chưa xác nhận quan hệ F2–Z8; chưa có ca kích hoạt Z8; ngoại lệ chưa nghiệm thu; baseline của B1 cần xác minh riêng”. Completed trong CBC không thay các bằng chứng đó.

Với bài phụ, kiểm tra scope/localization, release, đúng tenant, bộ lọc, trợ giúp activity và tài liệu SAP về nội dung mặc định. Không sao chép dữ liệu demo chỉ vì danh sách rỗng. Nếu đúng thiết kế không có dòng chuẩn, ghi “không tồn tại dòng theo phạm vi khóa/bộ lọc đã xác nhận”, kèm nguồn và thời điểm. Việc cần tạo giá trị khách hàng phải xuất phát từ yêu cầu đã phân tích.

## 14. Tiêu chí hoàn tất

Một activity được chọn đúng khi chức năng của nó thực sự đáp ứng một phần hành vi yêu cầu, các phụ thuộc đã được tìm và ngữ cảnh áp dụng đã xác nhận. Một baseline đủ rõ khi người khác phân biệt được chuẩn tham chiếu với trạng thái của tenant. Một ngoại lệ đủ cơ sở thực hiện khi giá trị, phạm vi, lý do và quyết định chấp nhận đã được liên kết.

Bàn giao hoàn tất cần cả bằng chứng giá trị lẫn bằng chứng hành vi: đúng activity và khóa, đúng giá trị sau Save/chuyển, đúng ca kích hoạt quy tắc, cùng đối chiếu chứng từ và bút toán trong phạm vi liên phân hệ. Đó là cách SAP Functional giữ được sự liên tục từ quyết định nghiệp vụ tới kết quả vận hành.
