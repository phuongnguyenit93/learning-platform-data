# Kiểm tra điều kiện tiên quyết và tác động của lựa chọn khó thay đổi trước khi xác nhận

## Mục tiêu bài học

Trong SAP S/4HANA Cloud Public Edition, một số quyết định cấu hình ban đầu tạo nền tảng cho nhiều phân hệ và có giới hạn thay đổi sau khi lưu hoặc xác nhận. Người làm SAP Functional cần biết mình sắp xác nhận điều gì, bằng chứng nào chứng minh đã sẵn sàng và hậu quả nào xuất hiện nếu chọn sai.

Sau bài học này, bạn có thể:

- Phân biệt điều kiện kỹ thuật của ứng dụng với điều kiện nghiệp vụ để quyết định.
- Nhận diện mốc lưu, xác nhận hoặc triển khai có thể thu hẹp khả năng sửa lựa chọn.
- Kiểm tra các quyết định về phạm vi, tài chính và tổ chức bằng dữ liệu đại diện.
- Đánh giá tác động giữa FI, CO, mua hàng, bán hàng, sản xuất và logistics.
- Ghi nhận lý do tiếp tục hoặc tạm dừng trước một lựa chọn khó thay đổi.

Các ví dụ dưới đây là tình huống học tập độc lập. Không có thao tác cấu hình hoặc kiểm thử SAP thực tế nào được thực hiện trong bài.

## 1. Nút khả dụng chưa chứng minh quyết định đã sẵn sàng

Một ứng dụng có thể cho phép người dùng bấm Save, Confirm hoặc Complete Activity khi các điều kiện kỹ thuật đã được đáp ứng. Tuy nhiên, hệ thống không thể tự biết mọi yêu cầu của doanh nghiệp, kế hoạch triển khai hoặc thỏa thuận giữa các nhóm nghiệp vụ.

Ví dụ, một mã nhà máy có thể đúng định dạng và được gán vào một công ty hợp lệ. Điều đó chưa chứng minh nhà máy ấy thuộc đúng công ty theo thiết kế được duyệt. Tương tự, chọn một đồng tiền có trong danh sách không có nghĩa đồng tiền ấy phù hợp với yêu cầu báo cáo tập đoàn.

Cần kiểm tra hai lớp:

| Lớp điều kiện | Câu hỏi cần trả lời | Ví dụ bằng chứng |
|---|---|---|
| Kỹ thuật và quy trình hệ thống | Ứng dụng có đủ dữ liệu bắt buộc, bước trước và quyền phù hợp chưa? | Trạng thái hoạt động, kiểm tra nhất quán, thông báo hệ thống |
| Nghiệp vụ và triển khai | Lựa chọn có đúng yêu cầu và phạm vi triển khai không? | Thiết kế đã thống nhất, quyết định tài chính, sơ đồ tổ chức, kết quả đối chiếu |

Một quyết định cần cả hai lớp. “Hệ thống không báo lỗi” chỉ là một phần bằng chứng.

### 1.1. Xác định chính xác hành động sắp làm

Không gom mọi nút thành “lưu cấu hình”. Trước khi thực hiện, hãy diễn đạt bằng một câu đầy đủ:

> Tôi sắp xác nhận lựa chọn nào, trong workspace và tenant nào, tại mốc nào, để tạo ra kết quả gì?

Các câu sau có mức tác động khác nhau:

- Lưu một bản nháp để nhóm cùng rà soát.
- Lưu lựa chọn tài chính nền tảng.
- Xác nhận phạm vi lần đầu.
- Xác nhận một nhóm đơn vị tổ chức.
- Triển khai phạm vi và tổ chức sang target.

Không dựa vào cảm giác rằng “chưa triển khai nên vẫn sửa tất cả được”. Mốc làm hạn chế khả năng sửa có thể xuất hiện sớm hơn thao tác triển khai.

## 2. Phân loại khả năng thay đổi theo từng đối tượng

Trong bài, “khó thay đổi” gồm những lựa chọn không có thao tác sửa thông thường sau một mốc, lựa chọn chỉ được bổ sung theo giới hạn và lựa chọn có thể cần đánh giá đặc biệt nếu sai. Không nên dùng một kết luận chung cho toàn bộ Public Edition.

| Nhóm | Đặc điểm cần kiểm tra | Cách chuẩn bị |
|---|---|---|
| Còn sửa trong giai đoạn chuẩn bị | Đối tượng chưa vượt mốc xác nhận và còn chức năng sửa phù hợp | Hoàn tất rà soát trước khi chuyển trạng thái |
| Có thể bổ sung theo quy trình | Có khả năng mở rộng nhưng không đồng nghĩa được xóa lựa chọn cũ | Phân biệt thêm mới với thay thế hoặc rút bỏ |
| Bị khóa trong luồng thông thường | Giá trị hoặc đối tượng không còn sửa/xóa theo cách ban đầu sau một mốc | Xác minh kỹ trước mốc, không dùng làm dữ liệu thử |
| Cần đánh giá ngoại lệ | Có thể phải nhờ hỗ trợ hoặc xem xét phương án hệ thống | Không coi ngoại lệ là phương án quay lui đã bảo đảm |

Cần tra đúng tài liệu cho release, landscape, loại workspace và đối tượng đang dùng. Một hướng dẫn cho sandbox, Evaluation workspace hoặc một tính năng chuyên biệt không tự áp dụng cho môi trường triển khai khác.

### 2.1. Bảng các mốc tiêu biểu trong CBC

| Quyết định | Mốc phải chú ý | Điểm cần kiểm tra trước mốc |
|---|---|---|
| Phạm vi quốc gia, bundle và scenario | Hoàn tất/xác nhận scoping | Danh sách chọn có đúng phạm vi; có phần nào chỉ được chọn ban đầu không |
| Primary finance settings | Save và xác nhận lựa chọn | Fiscal year variant, group currency và căn cứ lựa chọn |
| Đơn vị và quan hệ tổ chức | Confirm các đối tượng liên quan | Mã, phạm vi, quan hệ và các đối tượng thật sự cần triển khai |
| Có demo data cho target hỗ trợ | Quyết định khi gán target tương ứng | Mục đích môi trường và giới hạn kéo theo |
| Cặp source/target country trong CLT | Xác nhận lựa chọn tương ứng | Khả năng đáp ứng của nội dung nguồn cho quốc gia đích |
| Triển khai scope và tổ chức | Deploy và xác nhận | Các bước trước hoàn tất, target đúng và tác động đã được đánh giá |

Bảng là danh sách điểm kiểm soát, không thay thế tài liệu giới hạn của từng chức năng. Các phần sau giải thích những điểm quan trọng và cách dùng bằng chứng để ra quyết định.

## 3. Kiểm tra điều kiện tiên quyết theo bốn lớp

### 3.1. Đúng ngữ cảnh và đúng quyền

Trước tiên đối chiếu:

- CBC environment và workspace hiện tại.
- Loại workspace và mục đích sử dụng.
- Deployment target, system và tenant thực tế.
- Landscape và release áp dụng.
- Người thực hiện cùng quyền cho hành động sắp làm.

Sai ngữ cảnh làm mọi bước kiểm tra tiếp theo mất ý nghĩa. Một lựa chọn đúng cho workspace đánh giá chưa chắc đúng cho workspace triển khai. Cùng một development system cũng có thể có tenant phục vụ các nhiệm vụ khác nhau.

Quyền bấm nút và quyền quyết định nghiệp vụ là hai vấn đề riêng. Người có quyền kỹ thuật cần thực hiện theo quyết định thuộc trách nhiệm của nhóm nghiệp vụ. Ngược lại, một người xác nhận yêu cầu tài chính chưa chắc có quyền thao tác hoạt động trong CBC.

SAP công bố quyền riêng cho các nhiệm vụ như primary finance settings, hoàn tất hoạt động, gán target và Changes via Edit. Cần dùng phân quyền phù hợp thay vì nhờ một tài khoản có quyền rộng thực hiện mà không hiểu quyết định. [SAP Help – Standard Roles and Authorizations for Business Configuration](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/2c6051e1ad32425c981dae29b8cf598d.html).

### 3.2. Các hoạt động trước và phụ thuộc đã rõ

Lập danh sách điều kiện theo chính hoạt động. Ví dụ:

| Hoạt động đang chuẩn bị | Câu hỏi kiểm tra |
|---|---|
| Hoàn tất scoping | Target đã gán đúng chưa, danh sách chọn đã được rà soát chưa? |
| Lưu primary finance settings | Phạm vi đã đạt điều kiện của bước; quyết định tài chính đã đủ chưa? |
| Xác nhận tổ chức | Các đơn vị và quan hệ cần thiết có đúng thiết kế không? |
| Triển khai | Các hoạt động của giai đoạn trước có hoàn tất và nhất quán không? |

Không đánh dấu hoàn tất một hoạt động chỉ để mở khóa hoạt động sau. Nếu nội dung chưa đúng, trạng thái Completed chỉ tạo một tín hiệu sai về mức độ sẵn sàng.

Khi phạm vi thay đổi, phải rà lại phụ thuộc. Thêm một quy trình có thể kéo theo nhu cầu về tổ chức, cấu hình, dữ liệu chủ và kiểm thử. Việc một bước từng hoàn tất không bảo đảm các giả định cũ vẫn đủ cho phạm vi mới.

### 3.3. Quyết định nghiệp vụ đã có căn cứ

Những dữ kiện như năm tài chính, đồng tiền tập đoàn, quốc gia triển khai và cấu trúc pháp nhân không nên được chọn theo giá trị mặc định để thử.

Mỗi quyết định cần xác định:

1. Yêu cầu nghiệp vụ cụ thể.
2. Phạm vi áp dụng.
3. Giá trị được chọn và các phương án đã loại.
4. Người chịu trách nhiệm xác nhận nội dung.
5. Tài liệu hoặc kết quả phân tích làm căn cứ.
6. Vấn đề chưa giải quyết và tác động của nó.

Nếu hai tài liệu đưa ra hai đồng tiền tập đoàn khác nhau, trạng thái là **mâu thuẫn chưa giải quyết**, không phải “đã có tài liệu nên đạt”. Cần thống nhất nội dung trước mốc khóa.

### 3.4. Đã đánh giá bước tiếp theo và khả năng khắc phục

Đặt câu hỏi: sau xác nhận, những gì sẽ dựa vào quyết định này?

- Hoạt động cấu hình nào sẽ xuất hiện hoặc bị giới hạn?
- Đơn vị tổ chức nào sẽ dùng làm phạm vi dữ liệu chủ?
- Báo cáo tài chính và chi phí sẽ đối chiếu theo kỳ, tiền tệ và tổ chức nào?
- Các kịch bản mua hàng, bán hàng, sản xuất và logistics sẽ sử dụng những mã nào?
- Kế hoạch chuyển đổi dữ liệu và tích hợp có tham chiếu các định danh này không?
- Nếu phát hiện sai, chức năng thông thường nào còn cho phép sửa?

Một bản xuất hoặc ảnh chụp cấu hình giúp lưu bằng chứng nhưng không mặc nhiên là bản sao có thể khôi phục toàn bộ tenant. Không gọi một tệp tải về là “phương án rollback” nếu chưa có cơ chế khôi phục được xác nhận cho đối tượng ấy.

## 4. Phạm vi nghiệp vụ: kiểm tra lựa chọn ban đầu và khả năng mở rộng

### 4.1. Không chọn rộng chỉ để tránh thiếu

Danh sách phạm vi cần xuất phát từ quy trình doanh nghiệp sẽ triển khai, quốc gia áp dụng và các điều kiện liên quan. Chọn mọi scenario “để sau này có thể cần” tạo thêm phạm vi phải hiểu, cấu hình và kiểm thử.

Ngược lại, bỏ qua một lựa chọn chỉ có ở lần đầu có thể làm mất phương án cần thiết. Cách xử lý là rà soát những quyết định nền tảng trước xác nhận, không phải chọn tất cả.

Trong Define Scope, SAP nêu rằng sau xác nhận không thể xóa các quốc gia/region, bundle hoặc scenario đã chọn theo luồng này; có thể bổ sung phạm vi theo quy trình phù hợp. SAP cũng yêu cầu hoàn tất gán deployment target trước khi xác nhận scoping và lưu ý không có kiểm tra license tự động cho scenario phụ thuộc license. [SAP Help – Defining Scope](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/3c391b7b79604a608e02d4914f6b1fbf/36afd912a1a944e2ab1b07e3de2c1ed3.html?locale=en-US).

Vì vậy, không dùng việc một scenario có thể được chọn trên màn hình làm bằng chứng quyền sử dụng đã đầy đủ. Cần đối chiếu điều kiện sản phẩm và yêu cầu hỗ trợ liên quan theo phạm vi thực tế.

### 4.2. Rà soát riêng các scenario chỉ cho initial scope

SAP Learning mô tả bộ lọc Selection Allowed để nhận diện các scenario chỉ được thêm ở lần scoping ban đầu, gồm các lựa chọn ledger quan trọng. Không giả định một ledger scenario bị bỏ sót có thể được bổ sung giống một quy trình thông thường qua Edit. [SAP Learning – Defining Localizations and Scope](https://learning.sap.com/courses/configuring-sap-s4hana-cloud-public-edition-with-sap-central-business-configuration/defining-localizations-and-scope_b21b44bb-a7eb-418e-8c64-da171b2a4f18).

Trước xác nhận lần đầu, nhóm tài chính cần diễn đạt yêu cầu bằng nội dung nghiệp vụ: chuẩn mực và góc nhìn báo cáo nào cần có, áp dụng cho phạm vi nào, từ thời điểm nào. Sau đó mới ánh xạ sang scenario phù hợp và kiểm tra giới hạn phiên bản.

Không xem tên một ledger là lời giải duy nhất cho yêu cầu báo cáo. Cần xác nhận thiết kế đáp ứng yêu cầu, các giả định tài chính liên quan và tác động đến những công ty trong phạm vi.

Một bảng kiểm phạm vi có thể gồm:

| Yêu cầu | Lựa chọn liên quan | Chỉ được chọn ban đầu? | Điều kiện khác | Kết luận |
|---|---|---|---|---|
| Quy trình mua hàng của đợt triển khai | Scenario tương ứng | Đã tra cứu | Phạm vi quốc gia và tổ chức | Đạt/chưa đạt |
| Góc nhìn báo cáo tập đoàn | Ledger scenario phù hợp | Đã tra cứu riêng | Quyết định tài chính | Đạt/chưa đạt |
| Tích hợp với sản phẩm bổ sung | Scenario tích hợp | Đã tra cứu | License, chuẩn bị kết nối, hỗ trợ nếu cần | Đạt/chưa đạt |

Không để cột “chỉ được chọn ban đầu” trống rồi hiểu là không có giới hạn.

### 4.3. Một quyết định chuyên biệt: source/target country trong CLT

Nếu dự án dùng Configuration Localization Tool, cần đánh giá khả năng đáp ứng của nội dung nguồn và các giới hạn của công cụ trước khi chọn. SAP nêu cặp source country/region và target country/region chỉ được chọn một lần, không thể đổi tổ hợp sau lựa chọn. Đây là trường hợp phải kiểm tra đúng tính năng đang áp dụng, không phải nguyên tắc chọn quốc gia chung cho mọi dự án. [SAP Help – Configuration Localization Tool: Process Flow](https://help.sap.com/docs/r/55c9333eed324cd284f6c4e5dab8462f/SHIP3.0/en-US/74d44629964a41a2ab68ba84c62055da.html).

Cần tách “nội dung kỹ thuật có thể sao chép” khỏi “đáp ứng đầy đủ yêu cầu địa phương”. Nếu chưa xác nhận tính khả thi nghiệp vụ cho quốc gia đích, không chọn một quốc gia nguồn gần giống chỉ để đi tiếp.

## 5. Primary finance settings: mốc quan trọng có thể là Save

### 5.1. Đừng chờ đến Complete Activity mới kiểm tra

Trong hoạt động Specify Primary Finance Settings, SAP yêu cầu chọn fiscal year variant và group currency. Tài liệu xác định đây là quyết định một lần; sau khi lưu không thể đổi các lựa chọn này theo hoạt động. Vì vậy cần rà soát trước Save, không chờ đến Complete Activity. Nếu chọn template SZ, phần định nghĩa chi tiết được thực hiện qua hoạt động phù hợp; điều đó không đồng nghĩa có thể tùy ý đổi lựa chọn nền tảng đã lưu. [SAP Help – Specifying Primary Finance Settings](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/27a01436bfd244da8ce29b567813994d.html).

Phải đọc cảnh báo tại đúng điểm thao tác. Một người chỉ kiểm tra ở màn hình tổng kết có thể đã vượt qua mốc khóa từ trước.

### 5.2. Kiểm tra fiscal year variant bằng các ngày cụ thể

Không chỉ hỏi “dùng năm dương lịch hay không”. Cần làm rõ:

- Ngày bắt đầu và kết thúc năm tài chính.
- Cách đặt tên năm tài chính.
- Các kỳ thông thường và kỳ đặc biệt theo yêu cầu.
- Những quy trình và báo cáo cần đối chiếu theo kỳ.
- Giới hạn của lựa chọn được cung cấp cho release và phạm vi hiện tại.

SAP liệt kê K4 là năm dương lịch, 12 kỳ thông thường và 4 kỳ đặc biệt; V3 là năm từ tháng 4 đến tháng 3, với cách chuyển năm tương ứng. Template SZ có yêu cầu cấu hình chi tiết và các giới hạn riêng cần tra cứu. Không chọn template chỉ vì tên có chữ “configurable”. [SAP KBA 3693106 – Global Fiscal Year Variant Practices](https://userapps.support.sap.com/sap/support/knowledge/en/3693106).

Ví dụ học tập: doanh nghiệp yêu cầu năm bắt đầu 01/04 và kết thúc 31/03, gọi năm theo năm bắt đầu. Ngày 15/02/2027 phải thuộc kỳ 11 của năm tài chính 2026 trong yêu cầu này. Nếu một lựa chọn đang khiến nhóm kỳ vọng ngày ấy thuộc kỳ 2 của năm 2027, hai bên đang dùng hai lịch khác nhau.

Đây là phép kiểm tra thiết kế bằng ngày đại diện, chưa phải kết luận chọn một mã chỉ dựa vào ví dụ. Cần kiểm tra thêm phạm vi hỗ trợ, yêu cầu kỳ đặc biệt và các điều kiện của hệ thống.

Nên có ít nhất các điểm ngày: đầu năm, cuối năm, hai phía của ranh giới năm và một ngày giữa năm. Những ngày này bộc lộ sai giả định tốt hơn việc chỉ đọc tên variant.

### 5.3. Kiểm tra group currency từ yêu cầu tập đoàn

Ghi rõ đồng tiền tập đoàn được yêu cầu và phạm vi áp dụng. Không lấy đồng tiền của một hóa đơn hoặc đồng tiền thông dụng của một quốc gia làm căn cứ thay thế.

Ví dụ, thiết kế yêu cầu group currency là EUR nhưng màn hình đang chọn USD. Việc một công ty dùng VND cho giao dịch trong ví dụ không giải quyết được mâu thuẫn EUR–USD. Cần đối chiếu đúng loại tiền tệ đang được quyết định.

Bằng chứng nên ghi cả tên trường và giá trị. Một ảnh chỉ có chữ EUR nhưng không hiện ngữ cảnh có thể là một trường tiền tệ khác, không chứng minh đúng primary finance setting.

### 5.4. Kiểm tra tác động của demo data theo đúng môi trường

Với các target nhất định hỗ trợ demo data, quyết định đưa demo data vào có giới hạn riêng. SAP nêu đây là lựa chọn một lần cho trường hợp partner demo hoặc customer sandbox được mô tả; không thể bổ sung demo data sau đó bằng lựa chọn ấy. Không áp dụng công tắc này như một chức năng chung của mọi target. [SAP Help – Assigning a Deployment Target](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/95fd314987594c85a9cdbe604b808919.html?locale=en-US&state=PRODUCTION&version=SHIP3.0).

Tài liệu primary finance settings cũng nêu trường hợp có demo data chỉ chọn được K4 và USD ở bước này. Nếu nhu cầu học tập hoặc đánh giá cần một lịch hay group currency khác, phải kiểm tra sự phù hợp của môi trường trước khi đi xa hơn. [SAP Help – Specifying Primary Finance Settings](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/27a01436bfd244da8ce29b567813994d.html).

Không biến một môi trường minh họa có các giả định cố định thành bằng chứng rằng lựa chọn triển khai của doanh nghiệp cũng phải giống vậy.

## 6. Tổ chức: xác nhận đúng đối tượng và đúng quan hệ

### 6.1. Rà soát một bảng ánh xạ, không chỉ một sơ đồ đẹp

Trước Confirm, đối chiếu từng đơn vị với thiết kế:

| Nội dung | Câu hỏi rà soát |
|---|---|
| Định danh | Mã có đúng và có bị dùng như mã thử không? |
| Ý nghĩa | Tên có mô tả đúng chức năng, địa điểm hoặc phạm vi không? |
| Quốc gia và công ty | Có đúng quan hệ pháp nhân/tổ chức đã thống nhất không? |
| Quan hệ giữa các đơn vị | Mua hàng, bán hàng, nhà máy và logistics dùng quan hệ nào? |
| Phạm vi cần triển khai | Đối tượng này thuộc đợt hiện tại hay được tạo thử? |
| Phụ thuộc sau đó | Dữ liệu chủ, tích hợp, chuyển đổi dữ liệu và kịch bản nào sẽ tham chiếu mã? |

Không cần đưa mọi quan hệ tổ chức vào một bảng duy nhất nếu quá phức tạp; có thể tách theo phân hệ nhưng phải kiểm tra các điểm giao nhau. Ví dụ, nhóm bán hàng và logistics cần thống nhất điểm liên kết của luồng giao hàng; nhóm mua hàng và tài chính cần thống nhất phạm vi công ty của nghiệp vụ mua.

### 6.2. Confirm không phải thao tác lưu nháp

SAP Learning phân biệt các entity chưa xác nhận trong khu vực chuẩn bị với entity đã Confirm; entity đã xác nhận không thể xóa theo cách thông thường được mô tả. Chỉ xác nhận những đơn vị thực sự dự định đưa sang hệ thống đích. Khả năng thêm tổ chức sau này không phải quyền xóa một đối tượng đã xác nhận sai. [SAP Learning – Selecting Finance Settings, Building the Organizational Structure, and Configuring the Standard Order Type](https://learning.sap.com/courses/configuring-sap-s4hana-cloud-public-edition-with-sap-central-business-configuration/selecting-finance-settings-building-the-organizational-structure-and-configuring-the-standard-order-type_f0e8fca7-b322-4840-ae5f-44421a00dbb7).

Nếu giao diện cho chọn một tập đơn vị để Confirm, hãy đọc chính danh sách đó. Một bảng thiết kế đúng không bảo đảm hộp thoại đang chọn đúng tập đối tượng. Đối tượng thử bị chọn nhầm vẫn có thể đi theo hành động xác nhận.

Không tạo thêm một mã “đúng” để che mã “sai” đã xác nhận rồi bỏ qua hậu quả. Trước hết phải đánh giá phạm vi đã ảnh hưởng, trạng thái triển khai và hướng xử lý được hỗ trợ.

### 6.3. Kiểm tra tác động liên phân hệ

| Phần lựa chọn | Nơi cần đánh giá tác động |
|---|---|
| Công ty và phạm vi tài chính | Kế toán, báo cáo và dữ liệu chủ liên quan |
| Nhà máy và vị trí logistics | Mua hàng, quản lý tồn, sản xuất, giao hàng theo quy trình |
| Tổ chức mua hàng | Trách nhiệm mua và dữ liệu/chứng từ mua |
| Tổ chức bán hàng và quan hệ liên quan | Đơn bán, giao hàng và hóa đơn theo thiết kế |
| Đối tượng dùng trong kiểm soát chi phí | Kế hoạch, ghi nhận và đối chiếu chi phí trong phạm vi áp dụng |
| Mã tổ chức làm khóa tích hợp | Ánh xạ hệ thống ngoài và dữ liệu chuyển đổi |

Bảng chỉ ra nơi cần tham vấn và kiểm tra, không khẳng định mọi lựa chọn đều tự động phát sinh cùng loại chứng từ hay bút toán. Hãy dùng luồng thực tế của dự án để xác định điều gì cần kiểm chứng.

## 7. Trước Deploy: kiểm tra sẵn sàng của toàn bộ giai đoạn

Theo hướng dẫn CBC, trước khi Deploy Scope and Organizational Structure cần hoàn tất các hoạt động của giai đoạn và có cấu trúc tổ chức đầy đủ cho từng quốc gia/region. Quá trình sau xác nhận gồm triển khai từ CBC và kích hoạt tại target; bấm Confirm chưa phải bằng chứng cả hai phần đã hoàn tất. [SAP Help – SAP Central Business Configuration, Deploying Scope and Organizational Structure](https://help.sap.com/doc/c38e987da8cf471f8888d703938f2ef1/SHIP3.0/en-US/SAPCentralBusinessConfiguration_ProjectExperience_en-US.pdf#page=80).

Một lượt rà soát trước Deploy nên kết nối các quyết định, thay vì chỉ nhìn từng hoạt động riêng:

1. Phạm vi hiện tại khớp danh sách nghiệp vụ đã thống nhất.
2. Các lựa chọn chỉ có ở giai đoạn ban đầu đã được đánh giá.
3. Thiết lập tài chính nền tảng khớp quyết định được xác nhận.
4. Tổ chức cần triển khai đúng mã, quan hệ và phạm vi.
5. Target khớp system và tenant đã được giao.
6. Các vấn đề còn mở không mâu thuẫn với điều kiện của bước triển khai.
7. Người theo dõi có thể đối chiếu tiến trình và trạng thái sau triển khai.

Không bấm nhiều lần vì tiến trình chưa hoàn tất ngay. Cần đọc trạng thái, thông báo và hướng dẫn xử lý phù hợp. Không đoán rằng tải lại trang sẽ đảo được lựa chọn đã gửi.

Khi có vấn đề, ghi rõ bước đã đi qua: mới lưu, đã xác nhận, đã gửi triển khai hay đã kích hoạt. Cùng một dữ kiện sai nhưng ở các trạng thái khác nhau có thể dẫn tới phương án xử lý khác nhau.

## 8. Lập bản đánh giá tác động trước khi quyết định

Một đánh giá có ích cần cụ thể đến đối tượng, không chỉ ghi “ảnh hưởng nhiều phân hệ”.

| Trường | Nội dung cần ghi |
|---|---|
| Quyết định | Giá trị hoặc tập đối tượng sắp xác nhận |
| Ngữ cảnh | Workspace, target, landscape, release |
| Mốc hạn chế thay đổi | Save, Complete Activity, Confirm hoặc mốc tương ứng |
| Căn cứ | Yêu cầu, tài liệu và người chịu trách nhiệm nội dung |
| Điều kiện tiên quyết | Điều kiện nào đã đạt, điều kiện nào còn thiếu |
| Phạm vi tác động | Công ty, quốc gia, tổ chức, quy trình và hệ thống liên quan |
| Ca kiểm tra | Dữ liệu đại diện cùng kết quả kỳ vọng |
| Khả năng sửa sau mốc | Chức năng được hỗ trợ và giới hạn đã xác minh |
| Vấn đề còn mở | Điều gì chưa rõ, ai xử lý, có chặn quyết định hay không |
| Kết luận | Tiếp tục hay tạm dừng, kèm lý do cụ thể |

Phân biệt ba trạng thái:

- **Đạt:** có bằng chứng phù hợp với tiêu chí.
- **Chưa đạt:** đã thấy một điều kiện không thỏa mãn.
- **Chưa xác minh:** còn thiếu bằng chứng để kết luận.

Không đổi “chưa xác minh” thành “đạt” vì gần đến lịch triển khai. Nếu một lựa chọn nền tảng phụ thuộc vào yêu cầu chưa thống nhất, phần việc đúng là giải quyết yêu cầu ấy.

### 8.1. Điều kiện nào thực sự cần dừng?

Nên dừng trước hành động xác nhận khi:

- Target hoặc workspace không khớp nhiệm vụ.
- Giá trị nền tảng mâu thuẫn với quyết định nghiệp vụ.
- Yêu cầu liên quan lựa chọn chỉ có lần đầu chưa được giải quyết.
- Một điều kiện kỹ thuật bắt buộc chưa thỏa mãn.
- Không rõ hành động sẽ khóa điều gì và chưa đọc được hướng dẫn áp dụng.
- Danh sách đối tượng sắp Confirm có mã thử hoặc quan hệ chưa thống nhất.

Không phải mọi việc còn mở đều chặn mọi mốc. Ví dụ, một tài liệu hướng dẫn người dùng cuối chưa hoàn thiện có thể được theo dõi sau nếu không ảnh hưởng tính đúng của lựa chọn hiện tại. Người phụ trách cần giải thích căn cứ cho việc tiếp tục và mốc hoàn thành phần còn lại.

## 9. Ba tình huống độc lập

### Ca A — Đã chọn được nhưng yêu cầu báo cáo còn mâu thuẫn

Nhóm tài chính chuẩn bị xác nhận scope lần đầu. Tài liệu thiết kế mới nhất yêu cầu một góc nhìn báo cáo tập đoàn bổ sung. Danh sách scope hiện tại chưa có lựa chọn liên quan. Một thành viên đề nghị xác nhận trước, sau đó “thêm bằng Edit”.

Chưa đủ căn cứ tiếp tục. Cần xác định yêu cầu ấy ánh xạ tới scenario nào, scenario có giới hạn initial scope không và các điều kiện áp dụng đã đủ chưa. Không chọn tất cả ledger scenario để thay cho phân tích.

Kết quả cần có trước xác nhận là một quyết định tài chính rõ ràng, ánh xạ scope được kiểm tra và danh sách cuối cùng đã được đối chiếu. Nếu không cần bổ sung, cũng cần ghi lý do từ yêu cầu thực tế, không dựa vào mong muốn hoàn thành nhanh.

### Ca B — Primary finance settings đang chọn giá trị mặc định

Một workspace chưa Save primary finance settings. Yêu cầu đã thống nhất là group currency EUR. Màn hình đang chọn USD. Người thực hiện cho rằng có thể Save để mở bước tổ chức rồi quay lại sửa sau.

Cần dừng trước Save và đối chiếu đúng trường. Tài liệu đã xác định Save là mốc quan trọng của hoạt động này. Không cần đợi đến Deploy mới xem lại.

Nếu môi trường có demo data và giới hạn lựa chọn khiến yêu cầu không thực hiện được, cần đánh giá sự phù hợp của môi trường. Không đổi yêu cầu doanh nghiệp thành USD chỉ để khớp những gì sandbox cho chọn.

### Ca C — Nhà máy đúng định dạng nhưng sai quan hệ

Thiết kế học tập quy định nhà máy P210 thuộc công ty C210. Bản chuẩn bị đang đặt P210 dưới C220; cả C210 và C220 đều có trong phạm vi, nên việc chọn C220 không nhất thiết bị phát hiện bằng một kiểm tra định dạng đơn giản. Chưa Confirm đơn vị này.

Người làm Functional cần đối chiếu quan hệ với thiết kế và sửa qua chức năng được phép ở trạng thái hiện tại, sau đó kiểm tra lại các quan hệ liên quan trước Confirm.

Nếu đã Confirm, không áp dụng giả định rằng vẫn có thể xóa rồi tạo lại vì “chưa có chứng từ”. Phải đọc giới hạn cho đối tượng đã xác nhận và đánh giá hướng xử lý phù hợp. Số lượng chứng từ bằng 0 chưa đủ để kết luận mọi lựa chọn có thể đảo.

## 10. Trình tự kiểm tra ngay trước xác nhận

Một trình tự ngắn có thể dùng trong phiên làm việc:

1. **Nêu hành động:** xác định nút và đối tượng sẽ bị tác động.
2. **Đọc ngữ cảnh:** workspace, target, tenant và trạng thái.
3. **Đọc giới hạn:** tìm mốc hạn chế sửa trong trợ giúp của đúng chức năng.
4. **Đối chiếu giá trị:** so dữ liệu trên màn hình với quyết định nghiệp vụ độc lập.
5. **Kiểm tra phụ thuộc:** phạm vi, tổ chức, tài chính và các yêu cầu sản phẩm.
6. **Kiểm tra bằng dữ liệu đại diện:** ngày, tổ chức hoặc trường hợp nghiệp vụ phù hợp.
7. **Đánh giá hậu quả:** các nhóm nào sẽ dùng lựa chọn và sửa sai bằng cách nào nếu có.
8. **Kết luận có căn cứ:** tiếp tục nếu đủ điều kiện; nếu thiếu, ghi chính xác mục cần xử lý.
9. **Sau thao tác:** đọc trạng thái thực tế và lưu bằng chứng tương ứng.

Trước khi thao tác có thể hoàn tất thêm một lượt đọc tên trường và giá trị cuối cùng. Đây là kiểm tra tại thời điểm thực hiện, không phải tổ chức lại toàn bộ vòng phê duyệt.

Không báo “xác nhận thành công” khi chỉ thấy hộp thoại đóng. Hãy đọc trạng thái và thông báo sau hành động. Nếu có xử lý nền, ghi nhận đang xử lý và tiếp tục theo dõi theo quy trình.

## 11. Bài tập tự thực hành

### Bài 1 — Chưa thống nhất lựa chọn ban đầu

Bạn chuẩn bị Complete Activity trong Define Scope lần đầu. Nhu cầu bổ sung một góc nhìn kế toán tập đoàn vẫn đang được nhóm tài chính thảo luận. Một thành viên nói mọi scope đều thêm được về sau.

1. Nhận định đó có đủ làm căn cứ tiếp tục không?
2. Cần kiểm tra những dữ kiện nào?
3. Vì sao chọn tất cả lựa chọn có sẵn không giải quyết được vấn đề?

### Bài 2 — Save hay Complete Activity?

Primary finance settings chưa lưu. Tài liệu được xác nhận ghi group currency EUR; màn hình hiện USD. Đồng nghiệp muốn Save trước nhưng chưa Complete Activity.

1. Cần dừng trước nút nào?
2. Bằng chứng nào cần đối chiếu?
3. Việc chưa triển khai có bảo đảm còn đổi được không?

### Bài 3 — Kiểm tra lịch năm tài chính

Yêu cầu học tập là năm tài chính từ 01/04 đến 31/03 và gọi năm theo năm bắt đầu. Dùng các ngày sau:

- 31/03/2027.
- 01/04/2027.
- 15/02/2027.

1. Mỗi ngày thuộc năm tài chính và kỳ thông thường nào theo yêu cầu?
2. Những kết quả này giúp phát hiện loại sai lệch nào?
3. Có thể chỉ dựa ba ngày này để bỏ qua tài liệu giới hạn của variant không?

### Bài 4 — Đơn vị tổ chức tạo thử

Trong danh sách chờ Confirm có ba đơn vị dùng cho triển khai và một đơn vị có hậu tố TEST do người học tạo. Thiết kế đã duyệt không có đơn vị TEST. Người thực hiện chọn tất cả vì cho rằng sau này xóa cũng được.

1. Cần làm gì trước Confirm?
2. Vì sao một đơn vị chưa có chứng từ vẫn cần được kiểm tra?
3. Nếu đơn vị đã Confirm, cần xác định những gì trước khi xử lý?

### Bài 5 — Kỹ thuật đạt nhưng nghiệp vụ chưa đạt

Các trường bắt buộc đã nhập, hệ thống không báo lỗi và nút xác nhận khả dụng. Tuy nhiên, hai sơ đồ tổ chức ghi một nhà máy thuộc hai công ty khác nhau.

1. Trạng thái nên ghi là đạt, chưa đạt hay chưa xác minh?
2. Ai cần giải quyết mâu thuẫn về nội dung?
3. Có thể dùng việc nút khả dụng để thay cho quyết định đó không?

### Bài 6 — Bản xuất có phải phương án quay lui?

Nhóm đã tải một tệp danh sách cấu hình. Một thành viên cho rằng có thể xác nhận tùy ý vì có tệp để khôi phục nếu sai.

1. Kết luận này đang thiếu điều gì?
2. Tệp có giá trị gì trong kiểm soát quyết định?
3. Cần kiểm tra gì về khả năng sửa sau mốc?

## 12. Gợi ý tự đối chiếu

### Bài 1

Chưa đủ căn cứ. Cần xác định yêu cầu kế toán cụ thể, scenario liên quan, giới hạn initial scope, phạm vi quốc gia và các điều kiện áp dụng. Không suy mọi lựa chọn đều bổ sung được qua Edit.

Chọn tất cả không thay thế một thiết kế tài chính; còn làm tăng phạm vi và có thể đưa vào các lựa chọn không phù hợp hoặc không đủ điều kiện sử dụng. Cần thống nhất đúng yêu cầu trước mốc liên quan.

### Bài 2

Dừng trước **Save**, vì đó là mốc được tài liệu hoạt động cảnh báo. Đối chiếu tên trường group currency, giá trị trên màn hình, quyết định nghiệp vụ, workspace và target.

Chưa Complete Activity hoặc chưa Deploy không tự bảo đảm có thể đổi lựa chọn đã lưu. Phải dùng giới hạn của chính hoạt động, không dùng suy luận theo trạng thái của bước sau.

### Bài 3

Theo yêu cầu đã cho:

| Ngày | Năm tài chính | Kỳ thông thường |
|---|---:|---:|
| 31/03/2027 | 2026 | 12 |
| 01/04/2027 | 2027 | 1 |
| 15/02/2027 | 2026 | 11 |

Các ngày cho thấy ranh giới năm và cách đánh số kỳ. Chúng giúp phát hiện việc nhầm năm dương lịch với năm tài chính bắt đầu tháng 4 hoặc nhầm quy ước gọi năm.

Chưa đủ để bỏ qua tài liệu hỗ trợ. Cần thêm yêu cầu kỳ đặc biệt, phạm vi áp dụng và giới hạn của lựa chọn trong release thực tế.

### Bài 4

Không xác nhận đơn vị TEST chỉ vì nó có trong danh sách. Rà soát đối tượng theo thiết kế, xử lý bản chuẩn bị bằng chức năng được phép rồi kiểm tra lại tập được chọn.

Mốc hạn chế có thể là Confirm, không cần chờ có chứng từ. Nếu đã Confirm, xác định đối tượng, quan hệ, trạng thái triển khai, dữ liệu phụ thuộc và hướng xử lý được hỗ trợ; không tự khẳng định có thể xóa.

### Bài 5

Có một mâu thuẫn nội dung đã biết nên điều kiện nghiệp vụ **chưa đạt**. Việc giá trị đúng là công ty nào còn cần được xác minh và thống nhất.

Người chịu trách nhiệm thiết kế tổ chức cùng các nhóm liên quan cần giải quyết mâu thuẫn. Nút khả dụng chỉ cho biết ứng dụng cho phép hành động trong điều kiện hiện tại; nó không thay thế quyết định nghiệp vụ.

### Bài 6

Thiếu bằng chứng về cơ chế khôi phục hỗ trợ cho lựa chọn và mốc cụ thể. Tệp danh sách hữu ích để so sánh trước/sau, truy vết và bàn giao; chưa tự tạo ra khả năng đảo trạng thái hệ thống.

Cần biết đối tượng nào còn sửa được, có thể bổ sung hay thay thế đến đâu, trường hợp nào cần đánh giá riêng và tác động đến dữ liệu đã phát sinh. Nếu chưa có phương án được xác minh, không gọi tệp là bảo đảm quay lui.

## 13. Những điểm cần giữ khi làm việc thực tế

- Xác định mốc hạn chế thay đổi của từng lựa chọn; không đợi đến Deploy mới kiểm tra.
- Quyền kỹ thuật, tính nhất quán hệ thống và sự đúng đắn nghiệp vụ là các điều kiện khác nhau.
- Khả năng thêm qua Edit không đồng nghĩa được xóa hoặc đổi mọi quyết định ban đầu.
- Dùng dữ liệu đại diện để kiểm tra năm tài chính, tổ chức và luồng liên phân hệ.
- Đối chiếu quyết định trên màn hình với nguồn nghiệp vụ độc lập, đúng workspace và target.
- Ghi rõ điều kiện đã đạt, điều kiện không đạt và điều kiện chưa xác minh.
- Chỉ kết luận theo trạng thái quan sát sau hành động; không suy từ việc đã bấm nút.

Một quyết định nền tảng được kiểm tra tốt giúp các bước cấu hình sau dựa trên cùng phạm vi và cùng giả định. Điều đó làm cho việc đối chiếu dữ liệu chủ, chứng từ, chi phí và bút toán giữa các phân hệ có cơ sở rõ ràng ngay từ đầu.
