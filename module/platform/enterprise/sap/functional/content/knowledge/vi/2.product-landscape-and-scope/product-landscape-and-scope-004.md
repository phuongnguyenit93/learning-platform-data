# Định vị vai trò FI, CO, MM, SD, PP và các thành phần logistics

## Mục tiêu học tập

Khi một quy trình SAP gặp sai lệch, tên màn hình đang mở chưa đủ để xác định nhóm chức năng phải xử lý. Một lần nhận hàng do kho thực hiện có thể đồng thời cập nhật lượng tồn, giá trị và tài khoản. Một xác nhận sản xuất có thể liên quan tiến độ, xuất dùng vật tư và chi phí. Người làm SAP Functional cần biết mỗi phạm vi chịu trách nhiệm cho điều gì và kết nối với phạm vi khác ở đâu.

Sau bài học, bạn có thể:

- Mô tả mục đích của FI, CO, MM, SD và PP theo câu hỏi nghiệp vụ chúng giải quyết.
- Phân biệt quản lý tồn kho, thực thi kho, giao hàng và vận tải trong phạm vi logistics.
- Nhận diện dữ liệu chủ, đơn vị tổ chức, chứng từ và đầu ra cần đối chiếu ở từng phạm vi.
- Chọn nhóm phối hợp dựa trên sự kiện và bằng chứng thay vì gán lỗi theo tên phân hệ.
- Theo dõi lượng, giá trị, công nợ và chi phí qua một ví dụ mua–sản xuất–bán.

Bài dùng tên phân hệ truyền thống để định vị chuyên môn. Trong SAP ECC, SAP S/4HANA và các hình thức triển khai khác nhau, sản phẩm, thành phần, ứng dụng và cách tổ chức cấu hình có thể khác. Bản đồ khái niệm này cần được đối chiếu với landscape thực tế trước khi chọn giải pháp cụ thể.

## 1. Bản đồ tổng quát: mỗi phạm vi trả lời một nhóm câu hỏi

| Phạm vi | Câu hỏi nghiệp vụ chủ đạo | Đối tượng hoặc đầu ra thường gặp |
|---|---|---|
| FI — Financial Accounting | Doanh nghiệp có tài sản, nợ, doanh thu, chi phí và công nợ nào; ghi nhận vào kỳ nào? | Tài khoản, chứng từ kế toán, khoản phải thu/phải trả, báo cáo tài chính |
| CO — Controlling / Management Accounting | Chi phí thuộc trách nhiệm nào, đối tượng nào; sản phẩm hoặc hoạt động có hiệu quả ra sao? | Cost center, order, chi phí kế hoạch/thực tế, phân bổ và phân tích chênh lệch |
| MM — Materials Management | Cần mua gì, từ ai, nhận bao nhiêu; vật tư đang có bao nhiêu và các giao dịch liên quan ra sao? | Yêu cầu mua, đơn mua, chứng từ vật tư, kiểm tra hóa đơn, dữ liệu vật tư |
| SD — Sales and Distribution | Bán cho ai, hàng gì, giá nào; giao và lập hóa đơn ra sao? | Đơn bán, điều kiện giá, giao hàng, hóa đơn và quan hệ chứng từ |
| PP — Production Planning | Cần sản xuất gì, khi nào, bao nhiêu, bằng vật tư và nguồn lực nào? | Nhu cầu, đề xuất hoạch định, lệnh sản xuất, xác nhận và tiến độ |
| Logistics và các thành phần thực thi | Hàng đi qua đâu, nằm ở đâu, được nhận, lấy, đóng gói, vận chuyển và giao thế nào? | Delivery, tác vụ kho, vị trí kho, đơn vận tải, trạng thái thực hiện |

Đây là phân chia theo mục đích, không phải ranh giới cứng. FI nhận nhiều đầu vào từ nghiệp vụ vận hành; CO dùng dữ liệu từ tài chính và sản xuất; PP cần vật tư do MM và kho bảo đảm; SD cần hàng và khả năng giao thực tế.

Một sự kiện có thể tạo nhiều biểu diễn liên quan. Chứng từ vật tư giải thích biến động lượng, chứng từ kế toán giải thích tác động giá trị, đối tượng CO giải thích nơi tập hợp chi phí. Chúng không phải ba nghiệp vụ độc lập để cộng tiền ba lần.

## 2. FI: ghi nhận giá trị và công nợ của doanh nghiệp

### 2.1. FI phụ trách điều gì?

FI tập trung vào kế toán tài chính: sổ cái, phải trả nhà cung cấp, phải thu khách hàng, tài sản và các nghiệp vụ kế toán liên quan. Một mục tiêu quan trọng là biểu diễn đầy đủ giao dịch theo tài khoản, kỳ và đơn vị tổ chức phù hợp.

Kế toán phải trả và phải thu theo dõi đối tác cụ thể, đồng thời liên hệ với sổ cái. Đây là lý do cần xem cả khoản công nợ lẫn tài khoản tổng hợp khi đối chiếu, không chỉ số tiền trên hóa đơn. [SAP Learning — Identifying the Basics of Financial and Management Accounting](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/identifying-the-areas-of-financial-and-management-accounting_e3512e3e-753c-4fc0-8e21-4391145368ef).

Những câu hỏi functional thường xử lý trong phạm vi FI:

- Sự kiện nào tạo bút toán, tài khoản Nợ/Có nào được sử dụng?
- Chứng từ ghi vào company code, ngày và kỳ nào?
- Phải thu hoặc phải trả thuộc đúng khách hàng, nhà cung cấp chưa?
- Khoản công nợ còn mở, đã thanh toán hay đã được bù trừ đúng cách?
- Số liệu tài khoản trung gian và sổ phụ có đối chiếu được với nguồn không?

### 2.2. FI không chỉ bắt đầu khi kế toán nhập chứng từ

Nhập kho có định giá, xuất bán hàng và hóa đơn nghiệp vụ có thể tạo tác động tài chính theo thiết kế. Do đó, cấu hình và dữ liệu đầu vào ở các phạm vi vận hành là một phần quan trọng của chất lượng kế toán.

Ví dụ, số tiền ghi sổ có thể đúng nhưng tài khoản tồn kho sai do dữ liệu định giá hoặc xác định tài khoản. Khi đó cần phối hợp với MM thay vì chỉ sửa một dòng kế toán ở cuối chuỗi.

Một đơn mua hoặc đơn bán được tạo thành công không mặc nhiên đồng nghĩa đã phát sinh bút toán thực tế. Phải xác định sự kiện nào có tác động ghi sổ trong mô hình nghiệp vụ đang xét.

## 3. CO: gắn chi phí và kết quả với trách nhiệm quản trị

### 3.1. CO nhìn cùng giá trị từ góc quản trị

CO giúp trả lời các câu hỏi về chi phí, đối tượng chịu phí, kế hoạch, thực tế và hiệu quả. Tùy phạm vi triển khai, công việc có thể gồm quản lý chi phí chung, chi phí sản phẩm, đối tượng tập hợp chi phí và phân tích kết quả.

Một số đối tượng cần phân biệt:

| Đối tượng hoặc khái niệm | Dùng để hiểu điều gì? |
|---|---|
| Cost center | Bộ phận hoặc nơi chịu trách nhiệm phát sinh, cung cấp và kiểm soát chi phí |
| Internal order | Tập hợp hoặc theo dõi chi phí cho một mục đích, hoạt động cụ thể theo thiết kế |
| Production order như đối tượng chi phí | Tập hợp chi phí liên quan một lệnh sản xuất và so sánh với đầu ra |
| Profit center | Góc nhìn trách nhiệm về kết quả và các giá trị được phân loại theo mô hình triển khai |
| Phân tích lợi nhuận | Kết quả theo sản phẩm, khách hàng, thị trường hoặc chiều phân tích đã thiết kế |

Không dùng các đối tượng này thay thế tùy ý cho nhau. Đúng tổng chi phí nhưng sai cost center hoặc order vẫn là sai kết quả quản trị.

### 3.2. Dòng chi phí nội bộ khác một khoản chi mới ra bên ngoài

Một bộ phận có thể phân bổ chi phí hoặc hoạt động cho đối tượng nhận. Việc nhận chi phí trên lệnh sản xuất không có nghĩa doanh nghiệp vừa thanh toán thêm đúng số tiền đó cho một nhà cung cấp.

Ví dụ, chi phí hoạt động máy được phân bổ từ cost center sang production order. Cần xác định nguồn, cơ sở lượng hoạt động, đơn giá và đối tượng nhận. Khi phân tích tổng chi phí, tránh cộng chi phí gốc và mọi lần phân bổ nội bộ như các khoản độc lập.

Trong S/4HANA, Universal Journal tích hợp dữ liệu FI và CO chặt chẽ hơn. Điều đó không làm mất các câu hỏi quản trị về đối tượng nhận chi phí hoặc phân loại đúng. [SAP Help — Universal Journal: FAQ](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3eb1567cf97543c08087efb0936964e6/8b8e5695c4dc4749a706f9fa2f6bda92.html).

### 3.3. Mua tồn kho không đồng nghĩa ghi chi phí CO ngay

Nếu doanh nghiệp mua vật tư để giữ trong kho, sự kiện nhận hàng có thể ghi nhận tài sản tồn kho. Khi xuất dùng vật tư cho cost center hoặc lệnh sản xuất, dòng chi phí mới đi tới đối tượng sử dụng theo thiết kế.

Mua tiêu dùng trực tiếp, mua tài sản và mua tồn kho có bản chất khác nhau. Không áp cùng một kết quả hạch toán chỉ vì cả ba đều dùng chức năng mua hàng.

## 4. MM: mua sắm, vật tư và các biến động tồn liên quan

### 4.1. MM không chỉ là tạo đơn mua

Những phạm vi thường gắn với MM gồm:

- Xác định và xử lý nhu cầu mua từ bên ngoài.
- Duy trì thông tin phục vụ mua sắm theo phạm vi hệ thống.
- Lập và xử lý đơn mua, hợp đồng hoặc thỏa thuận liên quan.
- Ghi nhận các biến động vật tư và theo dõi tồn kho ở mức quản lý tồn.
- Kiểm tra hóa đơn logistics và chuyển tác động sang kế toán.

Dữ liệu thường phải phối hợp gồm vật tư, đơn vị tính, dữ liệu mua, nhà cung cấp hoặc Business Partner theo nền tảng, thông tin định giá và các điều kiện giao dịch.

### 4.2. Điểm tích hợp điển hình với FI và CO

Trong mô hình mua tồn kho thông thường, đơn mua ghi nhận yêu cầu mua với nhà cung cấp; nhận hàng có định giá cập nhật lượng và giá trị; hóa đơn mua ghi nhận công nợ. GR/IR là tài khoản trung gian quan trọng để đối chiếu nhận hàng với hóa đơn trong tình huống liên quan. [SAP Learning — Understanding Purchasing (MM Integration)](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/understanding-purchasing-mm-integration).

Người làm MM cần phối hợp với FI để xác nhận tài khoản và công nợ, với CO để xác định đối tượng chịu phí khi có tiêu dùng, và với PP hoặc kho để xác nhận nhu cầu, lượng nhận và khả năng cung ứng.

Không nên kết luận hóa đơn thuộc riêng FI chỉ vì có bút toán. Hóa đơn tham chiếu đơn mua có thể cần kiểm tra số lượng, giá và điều kiện từ quy trình mua hàng trước khi tạo hoặc giải phóng xử lý tiếp.

### 4.3. Tồn kho cần được đọc theo phạm vi

Câu “vật tư còn 100 cái” chưa đủ. Cần biết plant, kho, loại tồn, đơn vị tính, lô hoặc thuộc tính liên quan và thời điểm. Tổng tồn có thể lớn hơn lượng được phép dùng cho sản xuất hoặc giao bán.

Một chênh lệch do chọn sai phạm vi báo cáo khác với chênh lệch do nhập kho thiếu. Functional phải thống nhất cách đọc dữ liệu trước khi phân tích nguyên nhân.

## 5. SD: điều kiện bán, thực hiện đơn và lập hóa đơn

### 5.1. SD phụ trách điều gì?

SD hỗ trợ chuỗi bán hàng và phân phối: thông tin khách hàng, vật tư phục vụ bán, đơn hàng, giá và điều kiện thương mại, giao hàng, lập hóa đơn cùng các điểm tích hợp liên quan.

Những câu hỏi thường gặp:

- Bán cho đối tác nào, giao cho ai và ai thanh toán?
- Hàng gì, số lượng nào, giá và điều kiện nào được áp dụng?
- Đơn có được phép giao, đã giao bao nhiêu, còn bao nhiêu?
- Phần nào đủ điều kiện lập hóa đơn, giá trị hóa đơn là bao nhiêu?
- Dữ liệu đã chuyển kế toán đúng và khoản phải thu có được theo dõi không?

Các vai trò đối tác có thể khác nhau. Không mặc định bên mua, bên nhận hàng và bên thanh toán luôn là một mã hoặc một địa chỉ.

### 5.2. Xuất kho và hóa đơn là hai điểm tích hợp khác nhau

Trong một luồng bán hàng tồn kho đơn giản, ghi nhận xuất kho làm giảm tồn và ghi nhận giá vốn; hóa đơn chuyển kế toán tạo doanh thu và khoản phải thu. Hai sự kiện phải được đối chiếu riêng theo tình huống. [SAP Learning — Understanding the Sell from Stock Process](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sales-fundamental-business-processes/understanding-the-sell-from-stock-process_f487b5b8-429f-4f14-bacf-39d063789bad).

Vì vậy:

- Có đơn bán chưa chứng minh đã giao hàng.
- Có hoạt động lấy hàng chưa chứng minh đã ghi nhận xuất kho.
- Có hóa đơn ở phần bán hàng chưa đủ để bỏ qua việc kiểm tra trạng thái chuyển kế toán.
- Có khoản phải thu chưa chứng minh đã thu tiền.

Các mô hình dịch vụ, trả trước, dự án hoặc ghi nhận doanh thu khác có thể có chuỗi và thời điểm khác. Cần giữ giả định của luồng đang xét rõ ràng, không biến một ví dụ bán tồn kho thành quy tắc cho mọi loại bán hàng.

### 5.3. SD cần phối hợp với ai?

SD cần MM và kho để hiểu lượng hàng thực tế, cần PP khi hàng được sản xuất để đáp ứng nhu cầu, cần FI để đối chiếu doanh thu và phải thu, và cần CO để phân tích giá vốn hoặc kết quả theo mô hình quản trị.

Nếu giá bán sai, có thể cần kiểm tra điều kiện giá và dữ liệu đầu vào. Nếu không giao được, có thể cần kiểm tra loại tồn, xác nhận lượng, trạng thái hoặc thực thi kho. Không phải mọi vấn đề trên đơn bán đều xuất phát từ cấu hình SD.

## 6. PP: hoạch định và thực hiện sản xuất

### 6.1. Từ nhu cầu tới lệnh và đầu ra

PP hỗ trợ xác định nhu cầu sản xuất, nhu cầu vật tư, thời gian và nguồn lực, sau đó thực hiện theo phương thức sản xuất của doanh nghiệp. Với mô hình sản xuất rời rạc dùng lệnh, chuỗi có thể gồm đề xuất hoạch định, tạo và phát hành lệnh, xuất vật tư, xác nhận và nhận thành phẩm.

Production order liên kết kế hoạch với thực hiện: cần sản xuất gì, bao nhiêu, khi nào, dùng thành phần và nguồn lực nào; đồng thời là một đối tượng liên quan chi phí. SAP mô tả lệnh sản xuất tích hợp với hoạch định năng lực, tính chi phí và quản lý tồn kho. [SAP Learning — Processing Production Orders](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/production-order-processing_b61dc067-bab8-461e-aa8a-2331d7d04bf4).

Không phải mọi phương thức sản xuất đều dùng đúng một kiểu lệnh và cùng cách xác nhận. Cần xác minh mô hình sản xuất trước khi thiết kế chi tiết.

### 6.2. Dữ liệu chủ ảnh hưởng tới cả lượng và chi phí

Những đối tượng thường cần làm rõ gồm:

| Dữ liệu | Ý nghĩa trong thiết kế |
|---|---|
| Material master | Đặc tính vật tư, hoạch định, mua hoặc tự sản xuất và định giá theo phạm vi liên quan |
| BOM — Bill of Materials | Thành phần và lượng cấu thành theo dữ liệu có hiệu lực |
| Routing hoặc dữ liệu công đoạn phù hợp | Trình tự công việc và lượng hoạt động cần thiết |
| Work center hoặc nguồn lực tương ứng | Nơi thực hiện, năng lực và liên hệ phục vụ tính chi phí |
| Dữ liệu lựa chọn phương án sản xuất | Cách chọn bộ dữ liệu sản xuất thích hợp trong hệ thống đích |

Sai đơn vị tính trong BOM có thể làm nhu cầu mua và xuất dùng sai. Sai thời gian hoạt động hoặc liên hệ cost center có thể làm chi phí lệnh sai dù số thành phẩm nhận vẫn đúng.

### 6.3. Tiến độ, biến động vật tư và chi phí là các bằng chứng khác nhau

Xuất dùng thành phần làm giảm tồn và đưa chi phí vật tư vào lệnh theo thiết kế. Xác nhận có thể ghi nhận lượng hoàn thành, phế phẩm và hoạt động; một số bước vật tư có thể được tự động hóa tùy thiết lập. Nhận thành phẩm cập nhật tồn và ghi nhận phần giá trị đầu ra liên quan lệnh.

Không mặc định rằng xác nhận cuối tự động thực hiện đúng mọi lần xuất và nhập. Cần kiểm tra thiết lập, kết quả vật tư và lỗi xử lý liên quan. Một lệnh có trạng thái hoàn thành vận hành cũng chưa chứng minh mọi công việc chi phí hoặc đóng kỳ đã hoàn tất.

## 7. Logistics: một phạm vi rộng gồm nhiều lớp thực thi

### 7.1. Logistics không phải một phân hệ duy nhất nằm ngoài MM, SD và PP

Trong doanh nghiệp, logistics liên quan dòng hàng và thông tin thực hiện: nhận hàng, tồn kho, lưu trữ, cấp phát, giao hàng và vận tải. Các chức năng này có quan hệ với MM, SD, PP và những thành phần chuyên biệt khác.

Khi người dùng nói “lỗi logistics”, cần hỏi bước nào, đối tượng nào và hệ thống nào đang giữ trạng thái. Không thể phân công xử lý chính xác chỉ từ từ “logistics”.

### 7.2. Quản lý tồn kho và quản lý kho chi tiết khác nhau

**Inventory Management**, thường gắn với MM-IM, quản lý lượng và giá trị tồn theo các phạm vi tổ chức như plant và storage location.

**Warehouse Management** đi sâu vào vị trí lưu trữ và hoạt động trong kho. Với EWM, có thể quản lý tới mức storage bin và xử lý các hoạt động kho chi tiết. SAP phân biệt rõ mức quản lý tồn của MM-IM với mức mô tả kho chi tiết của EWM. [SAP Help — Extended Warehouse Management](https://help.sap.com/docs/PRODUCT_ID/9832125c23154a179bfa1784cdc9577a/4ecb88b8b2422afee10000000a42189e.html).

| Câu hỏi | Lớp cần xem trước |
|---|---|
| Vật tư có bao nhiêu tại plant/kho và giá trị ra sao? | Quản lý tồn và kế toán định giá liên quan |
| Hàng nằm ở ô kệ nào, đang chờ cất hay chờ lấy? | Quản lý kho chi tiết |
| Giao hàng đã lấy, đóng gói và ghi nhận xuất chưa? | Delivery và lớp thực thi kho/giao hàng được dùng |
| Tồn ERP và thông tin kho chi tiết chưa đồng nhất? | Cả hai lớp, quan hệ đối tượng và trạng thái đồng bộ |

Không phải doanh nghiệp nào cũng cần EWM. Phải xác định giải pháp kho đang sử dụng, cách triển khai và khả năng được hỗ trợ của phiên bản đích, thay vì suy từ tên plant hoặc từ việc hệ thống là S/4HANA.

Nếu kho nằm ở hệ thống khác, cần xác định thông điệp, trạng thái và thời điểm cập nhật. Hàng đã di chuyển vật lý nhưng chưa hoàn tất cập nhật ERP là vấn đề khác với lượng ERP đã thay đổi nhưng người dùng xem sai phạm vi.

### 7.3. Giao hàng và vận tải cũng là hai lớp khác nhau

Delivery ghi nhận và tổ chức phần thực hiện nhận/giao theo thiết kế nghiệp vụ. Transportation Management tập trung vào nhu cầu vận chuyển, kế hoạch, đơn vận tải, nhà vận chuyển, chi phí và thực hiện vận tải theo phạm vi được triển khai.

TM có thể liên kết chi phí vận tải với quy trình mua dịch vụ và kế toán. Ví dụ, cơ chế freight settlement có thể sử dụng tích hợp MM để hỗ trợ các bước ghi nhận và kiểm tra hóa đơn tiếp theo. Không nên xem việc vận chuyển hoàn thành là bằng chứng công nợ nhà vận chuyển đã được xử lý xong. [SAP Help — Freight Settlement](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/7eb8bdf270d84b16ab8a755d09b11e81.html).

Một doanh nghiệp có thể tổ chức vận tải đơn giản hoặc dùng giải pháp chuyên biệt. Không mặc định mọi delivery đều tạo một freight order theo cùng một cách.

### 7.4. Chất lượng và bảo trì có thể tham gia chuỗi

Quality Management có thể tham gia kiểm tra và quyết định chất lượng, ảnh hưởng việc hàng được sử dụng hoặc giao tiếp theo tùy thiết kế. Vì vậy, “có tồn” không luôn đồng nghĩa “được phép xuất”.

Bảo trì thiết bị có thể tạo nhu cầu vật tư, dịch vụ và chi phí cho đối tượng bảo trì; qua đó liên hệ với mua hàng, kho và CO. Những phạm vi này cần được đưa vào bản đồ tích hợp khi tình huống có sử dụng, không tự động mở rộng mọi bài toán thành dự án triển khai tất cả thành phần.

## 8. Các đơn vị tổ chức cần biết để đọc đúng dữ liệu

| Đơn vị | Vai trò khái quát | Nhầm lẫn cần tránh |
|---|---|---|
| Company code | Phạm vi quan trọng của kế toán tài chính | Đồng nhất với một plant hoặc một kho |
| Controlling area | Phạm vi tổ chức quản lý chi phí theo mô hình CO | Coi mọi company code luôn có quan hệ một-một với nó |
| Plant | Đơn vị tổ chức quan trọng cho mua, tồn, sản xuất và giao hàng tùy thiết kế | Coi plant chỉ là nhà máy vật lý |
| Storage location | Phân chia tồn kho trong plant ở mức quản lý tồn | Coi đây là cùng đối tượng với storage bin |
| Purchasing organization | Phạm vi tổ chức của hoạt động mua hàng | Coi đây là mã nhà cung cấp hoặc company code |
| Sales organization và sales area | Phạm vi tổ chức cho bán hàng; sales area kết hợp các chiều bán hàng liên quan | Coi đơn bán chỉ cần mã khách hàng mà không cần phạm vi bán |
| Shipping point | Đơn vị phục vụ tổ chức hoạt động giao hàng theo thiết kế | Đồng nhất với mọi địa chỉ khách hàng hoặc kho |
| Warehouse number và storage bin | Phạm vi kho và vị trí chi tiết của giải pháp quản lý kho | Giả định mỗi kho MM luôn tương ứng một warehouse number độc lập |

Các quan hệ gán tổ chức phải được xác minh trong hệ thống. Một mã giống nhau về chữ không chứng minh hai đối tượng ở hai phạm vi là một.

## 9. Ví dụ xuyên mua–sản xuất–bán

### 9.1. Dữ kiện học tập

Doanh nghiệp A sản xuất thành phẩm F từ nguyên liệu R. Đây là một ca thống nhất để định vị chức năng, không phải hướng dẫn đầy đủ về quyết toán sản xuất.

- Mua và nhận **100 cái R**, đơn giá **20.000 VND/cái**, tổng **2.000.000 VND**; ghi nhận đủ hóa đơn mua, chưa thanh toán.
- Xuất **60 cái R** cho một lệnh sản xuất, giá trị **1.200.000 VND**.
- Lệnh nhận thêm **800.000 VND** chi phí hoạt động được phân bổ từ cost center theo dữ kiện đã xác nhận.
- Nhận **20 cái F**, giá trị chuẩn **100.000 VND/cái**, tổng **2.000.000 VND**.
- Bán và xuất **12 cái F**, giá bán **150.000 VND/cái**; lập đủ hóa đơn, chưa thu tiền.

Giả định không có tồn đầu kỳ, thuế, phụ phí, chiết khấu, tỷ giá, phế phẩm, trả hàng, đảo hoặc giao dịch khác. Không có chênh lệch giữa tổng chi phí lệnh của ca và giá trị thành phẩm nhận. Các bước dùng đúng tổ chức, vật tư, đối tượng chi phí và cùng thời điểm chốt. Chi phí hoạt động 800.000 VND là dòng phân bổ nội bộ đã xác định, không phải một hóa đơn hay khoản tiền chi thêm trong ca.

### 9.2. Định vị trách nhiệm qua từng sự kiện

| Sự kiện | Phạm vi dẫn dắt thường gặp | Phạm vi phối hợp | Điều cần đối chiếu |
|---|---|---|---|
| Đặt và nhận 100 R | MM, kho | FI | Đơn mua, nhận 100 R, tăng tồn 2.000.000 và bút toán liên quan |
| Hóa đơn mua R | Kiểm tra hóa đơn, phải trả | MM, FI | Đúng nhà cung cấp, tham chiếu, GR/IR và phải trả 2.000.000 |
| Tạo và thực hiện lệnh F | PP | MM, kho, CO | Thành phần, lượng sản xuất, thời điểm và đối tượng chi phí |
| Xuất 60 R cho lệnh | PP/MM và kho theo tổ chức công việc | FI, CO | Giảm 60 R, 1.200.000 giá trị vật tư, chi phí về đúng lệnh |
| Ghi nhận hoạt động 800.000 | PP, CO | Chủ dữ liệu nguồn lực và cost center | Cơ sở hoạt động, đơn giá, bên cung cấp và lệnh nhận |
| Nhận 20 F | PP/MM và kho | FI, CO | Tăng 20 F, giá trị 2.000.000; phần ghi Có liên quan lệnh đúng thiết kế |
| Đơn bán và xuất 12 F | SD, kho | MM, FI | Đúng khách hàng, lượng giao, giảm tồn và giá vốn 1.200.000 |
| Hóa đơn bán | SD | FI và phân tích kết quả liên quan | Doanh thu và phải thu 1.800.000, quan hệ chứng từ đúng |

“Phạm vi dẫn dắt” trong bảng là cách định hướng trao đổi, không phải quy tắc phân quyền bắt buộc cho mọi doanh nghiệp.

### 9.3. Kết quả lượng và giá trị mong đợi

| Chỉ tiêu | Phép đối chiếu | Kết quả |
|---|---|---|
| Tồn R | 100 − 60 | 40 cái, trị giá 800.000 VND |
| Tồn F | 20 − 12 | 8 cái, trị giá 800.000 VND |
| Tổng giá trị tồn R và F cuối ca | 800.000 + 800.000 | 1.600.000 VND |
| Chi phí vào lệnh theo dữ kiện | 1.200.000 + 800.000 | 2.000.000 VND |
| Giá trị F nhận từ lệnh | 20 × 100.000 | 2.000.000 VND |
| Giá vốn của lần bán | 12 × 100.000 | 1.200.000 VND |
| Doanh thu của lần bán | 12 × 150.000 | 1.800.000 VND |
| Lãi gộp đơn giản của lần bán | 1.800.000 − 1.200.000 | 600.000 VND |
| Phải trả nhà cung cấp R | Chưa thanh toán | 2.000.000 VND |
| Phải thu khách hàng | Chưa thu tiền | 1.800.000 VND |

Kiểm tra bảo toàn giá trị của phạm vi vật tư và sản xuất trong ví dụ:

```text
Giá trị R mua + chi phí hoạt động phân bổ
= 2.000.000 + 800.000
= tồn R cuối + tồn F cuối + giá vốn đã bán
= 800.000 + 800.000 + 1.200.000
= 2.800.000 VND
```

Phép đối chiếu này chỉ áp dụng cho dữ kiện đơn giản đã cho; không phải công thức thay thế toàn bộ báo cáo FI hoặc CO của doanh nghiệp. Không cộng số cái R với số cái F để kiểm tra bảo toàn lượng, vì chúng là hai vật tư khác nhau và có quan hệ chuyển đổi sản xuất riêng.

Chi phí lệnh được ghi Nợ bởi vật tư và hoạt động, đồng thời được ghi Có theo giá trị đầu ra tương ứng trong mô hình đang xét. Production order là đối tượng tập hợp chi phí, không phải tên một tài khoản sổ cái. Cần phân biệt dòng trên đối tượng CO với tài khoản FI thực sự khi đọc bút toán.

Ngay cả khi phần chênh lệch theo dữ kiện của lệnh bằng không, vẫn phải xác nhận những công việc hoàn tất và đóng kỳ mà quy trình thực tế yêu cầu. Không suy ra mọi bước kế toán sản xuất đã xong từ phép tính đơn giản này.

## 10. Dùng bản đồ vai trò để khoanh vùng sai lệch

| Hiện tượng | Đối tượng hoặc dữ liệu cần xem trước | Nhóm nên phối hợp |
|---|---|---|
| R còn 40 cái nhưng hệ thống báo không đủ cho lệnh khác | Plant, kho, loại tồn, lượng được phân bổ hoặc trạng thái liên quan | PP, MM, kho; chất lượng nếu có |
| Nhận R đúng lượng nhưng sai tài khoản | Dữ liệu định giá, đặc tính giao dịch, quy tắc xác định tài khoản và bút toán | MM, FI |
| Chi phí vật tư đúng nhưng về sai lệnh | Tham chiếu xuất dùng, reservation hoặc dữ liệu đối tượng nhận | PP, MM, CO |
| Nhận đủ F nhưng chi phí hoạt động quá cao | Lượng hoạt động, đơn giá, work center và cost center liên quan | PP, CO, chủ dữ liệu nguồn lực |
| Kho xác nhận đã lấy hàng nhưng tồn ERP chưa giảm | Trạng thái picking, ghi nhận xuất kho và đồng bộ của giải pháp kho | SD, MM, kho và tích hợp nếu có |
| Có hóa đơn bán nhưng chưa có phải thu như kỳ vọng | Trạng thái chuyển kế toán, lỗi, đối tác, tài khoản và ngày ghi sổ | SD, FI |
| Freight order đã hoàn thành nhưng còn vấn đề hóa đơn vận tải | Trạng thái settlement, dữ liệu dịch vụ và chứng từ kế toán tiếp theo | TM, MM, FI |
| Tổng chi phí đúng nhưng báo cáo theo bộ phận sai | Bộ lọc, cost center/profit center, quy tắc dẫn xuất và dữ liệu nguồn | CO, FI và phạm vi tạo giao dịch |

Trình tự xử lý nên là: xác định kết quả mong đợi, thống nhất phạm vi dữ liệu, tìm sự kiện hoặc dòng chứng từ đầu tiên bị lệch, rồi kiểm tra cấu hình và dữ liệu liên quan. Người phát hiện lỗi có thể nằm ở bước cuối chuỗi nhưng nguyên nhân ở một điểm bàn giao trước đó.

Không giải quyết vấn đề tích hợp chỉ bằng cách chuyển phiếu qua lại giữa các phân hệ. Một người điều phối cần giữ quan hệ chứng từ và kết quả đầu cuối, trong khi chuyên gia từng phạm vi xác nhận phần dữ liệu và quy tắc của mình.

## 11. Bài tập tự đối chiếu

### Đề bài

Xác định phạm vi chức năng và bằng chứng cần kiểm tra cho từng tình huống độc lập:

1. Doanh nghiệp đã mua và nhập vật tư tồn kho nhưng hỏi vì sao chưa thấy chi phí trên cost center sử dụng.
2. Lệnh đã nhận đủ thành phẩm, nhưng bộ phận kiểm soát chi phí chưa xác nhận công việc hoàn tất tài chính.
3. Nhân viên kho xác nhận đã lấy hàng, trong khi kế toán chưa thấy giá vốn xuất bán.
4. Đơn bán và hóa đơn có số lượng đúng nhưng khoản phải thu ghi vào khách hàng không đúng vai trò thanh toán.
5. Một báo cáo ERP cho biết có hàng ở storage location, nhưng nhân viên chưa biết hàng nằm ở ô kệ nào.

### Tự đối chiếu

**Tình huống 1:** Cần MM, FI và CO. Xác định đây là mua tồn kho hay tiêu dùng trực tiếp. Nếu mới ghi nhận tài sản tồn kho, việc chưa có chi phí cho cost center có thể đúng; cần xem sự kiện xuất dùng hoặc thiết kế tiêu dùng thực tế trước khi kết luận lỗi.

**Tình huống 2:** Cần PP và CO, có FI theo tác động đóng kỳ. Nhận thành phẩm chứng minh một phần đầu ra vận hành. Cần xem chi phí, giá trị đầu ra, trạng thái, chênh lệch và các công việc hoàn tất theo mô hình được triển khai.

**Tình huống 3:** Cần kho, SD, MM và FI. Picking khác ghi nhận xuất kho. Kiểm tra trạng thái delivery, sự kiện xuất kho, chứng từ vật tư/kế toán và đồng bộ nếu có; không tạo bút toán giá vốn thủ công chỉ vì hoạt động lấy hàng đã được xác nhận.

**Tình huống 4:** Cần SD và FI, cùng chủ dữ liệu đối tác. Xem vai trò đối tác, dữ liệu truyền sang hóa đơn và khoản phải thu. Đúng số lượng không đủ chứng minh đúng công nợ.

**Tình huống 5:** Cần phân biệt Inventory Management với giải pháp quản lý kho chi tiết. Kiểm tra doanh nghiệp có quản lý tới storage bin không, sử dụng hệ thống nào và dữ liệu vị trí được giữ ở đâu. Storage location không tự trả lời câu hỏi ô kệ.

Định vị đúng FI, CO, MM, SD, PP và logistics giúp người làm SAP Functional chọn đúng đối tượng để kiểm tra và đúng chuyên gia để phối hợp. Kết quả cần giữ xuyên suốt là sự nhất quán giữa hoạt động thực tế, dữ liệu chủ, chứng từ, lượng tồn, giá trị, công nợ và trách nhiệm chi phí.