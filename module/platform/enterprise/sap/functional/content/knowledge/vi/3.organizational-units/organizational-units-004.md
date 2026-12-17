# Thiết lập sales organization, distribution channel, division và sales area

## 1. Kết quả cần đạt khi thiết lập cấu trúc bán hàng

Cấu trúc bán hàng trả lời ba câu hỏi: **đơn vị nào bán**, **bán qua kênh nào** và **thuộc nhóm sản phẩm hoặc dịch vụ nào**. SAP biểu diễn ba chiều này bằng sales organization, distribution channel và division. Một tổ hợp hợp lệ của ba đơn vị tạo thành sales area.

Thiết lập không chỉ là tạo các mã riêng lẻ. Functional cần xác định những tổ hợp được phép, liên kết chúng với kế toán và nguồn thực hiện, sau đó kiểm chứng bằng dữ liệu chủ và giao dịch. Nếu chỉ có sales organization và các kênh nhưng thiếu tổ hợp sales area cần dùng, quy trình vẫn chưa sẵn sàng.

Trong **SAP_FUNCTIONAL**, cấu trúc này là điểm nối nghiệp vụ bán hàng với logistics, tài chính và kiểm soát chi phí. Việc bán sản phẩm còn có thể liên quan mua hàng hoặc sản xuất để có nguồn đáp ứng. Vì vậy, cần theo dõi từ cấu trúc tổ chức, dữ liệu khách hàng và vật tư đến đơn bán, giao hàng, hóa đơn và bút toán khi các bước đó nằm trong phạm vi.

Sau bài này, người học có thể:

- Giải thích vai trò của bốn khái niệm và phân biệt sales area với distribution chain.
- Thiết kế ma trận tổ hợp được phép theo yêu cầu nghiệp vụ.
- Xác định trình tự định nghĩa và gán đơn vị tổ chức.
- Chuẩn bị dữ liệu chủ đúng mức tổ chức để kiểm thử.
- Phân biệt lỗi cấu trúc với lỗi dữ liệu, giá, quyền hoặc thực hiện logistics.

## 2. Hiểu đúng các đơn vị và tổ hợp

### 2.1. Sales organization: đơn vị chịu trách nhiệm bán hàng

**Sales organization**, thường dịch là tổ chức bán hàng, phân chia doanh nghiệp theo trách nhiệm bán hàng. Đây không đơn thuần là tên một phòng kinh doanh hoặc một địa điểm kho.

Một sales organization được gán cho đúng một company code; một company code có thể có nhiều sales organization. Quan hệ này nối hoạt động bán hàng với phạm vi kế toán tương ứng. [SAP Learning — Organizational Units in Sales](https://learning.sap.com/courses/exploring-sap-s-4hana-sales-essentials/identifying-organizational-units-in-sap-s-4hana-sales_ddb48d1e-1f57-46bd-8d13-d8e4ef6d0560).

Không nên tạo một sales organization mới chỉ vì cần một chỉ tiêu báo cáo. Phải đánh giá trách nhiệm bán, quan hệ với company code, dữ liệu cần duy trì, quyền và tác động tới quy trình. Một yêu cầu phân tích theo nhóm nhân viên có thể phù hợp với chiều dữ liệu khác thay vì tăng số sales organization.

### 2.2. Distribution channel: cách tiếp cận thị trường

**Distribution channel**, hay kênh phân phối, biểu diễn cách hàng hóa hoặc dịch vụ đến khách hàng, ví dụ bán trực tiếp, bán buôn hoặc một kênh trực tuyến. Nó không phải tuyến vận chuyển hay điểm xuất hàng vật lý.

Một sales organization có thể sử dụng nhiều distribution channel; một mã kênh cũng có thể được gán cho nhiều sales organization theo thiết kế. Cần định nghĩa kênh và gán kênh vào đơn vị bán phù hợp.

Hai kênh khác nhau có thể có quy tắc hoặc dữ liệu kinh doanh khác nhau. Tuy nhiên, việc tạo mã kênh không tự sinh giá, chiết khấu hoặc điều kiện thanh toán. Các dữ liệu và thiết lập liên quan vẫn cần được chuẩn bị.

### 2.3. Division: nhóm sản phẩm hoặc dịch vụ trong cấu trúc bán

**Division** biểu diễn phân nhóm theo sản phẩm hoặc dịch vụ trong cấu trúc bán hàng. Có thể dùng để tổ chức trách nhiệm và phân tích hoạt động theo nhóm, chẳng hạn sản phẩm chính và dịch vụ.

Division không đồng nghĩa với company code, plant, kho hoặc một bộ phận nhân sự bất kỳ. Không nên ánh xạ mọi sơ đồ phòng ban thành division nếu không có nhu cầu nghiệp vụ phù hợp.

Trong dữ liệu và giao dịch, cần phân biệt division của vật tư, division ở phần đầu chứng từ và cách xử lý dòng hàng theo cấu hình. Không mặc định mọi hệ thống đều buộc chúng luôn giống nhau hoặc luôn cho phép khác nhau. Các tình huống bán chéo nhóm sản phẩm cần được thiết kế và kiểm thử riêng.

### 2.4. Distribution chain và sales area

```text
Distribution chain = Sales organization + Distribution channel
Sales area = Sales organization + Distribution channel + Division
```

SAP định nghĩa hai tổ hợp này riêng biệt. [SAP Help — Organizational Units and Structures in Sales](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/788bc95360267214e10000000a174cb4.html).

| Khái niệm | Thành phần | Ý nghĩa thực hành |
|---|---|---|
| Sales organization | Một đơn vị bán hàng | Trách nhiệm bán và quan hệ với company code |
| Distribution channel | Một kênh phân phối | Cách tiếp cận hoặc phục vụ thị trường |
| Division | Một nhóm sản phẩm hoặc dịch vụ | Chiều phân nhóm trong cấu trúc bán |
| Distribution chain | Sales organization và kênh | Một mức quan trọng của dữ liệu bán hàng vật tư và quan hệ plant |
| Sales area | Sales organization, kênh và division | Ngữ cảnh tổ chức của giao dịch và dữ liệu khách hàng liên quan |

Sales area là tổ hợp ba mã, không phải một mã thứ tư tùy ý đặt để thay cho cả ba. Trong một nhật ký thiết kế, nên ghi đủ cả bộ thay vì chỉ ghi tên mô tả như “bán lẻ nội địa”.

## 3. Thiết kế cấu trúc từ quy tắc kinh doanh

### 3.1. Tình huống học tập

Doanh nghiệp giả định có company code C100 đã được chuẩn bị. Doanh nghiệp muốn một sales organization chịu trách nhiệm bán hàng, với hai kênh và hai nhóm:

- Kênh trực tiếp bán sản phẩm và dịch vụ.
- Kênh bán buôn chỉ bán sản phẩm.
- Plant P1AB đã có sẵn trong C100 và là nguồn đáp ứng hàng hóa của ví dụ.
- Dịch vụ trong bài chỉ được kiểm tra cấu trúc và dữ liệu bán, chưa triển khai luồng thực hiện dịch vụ chi tiết.

Các mã dưới đây là ví dụ học tập. Trước khi nhập hệ thống, cần kiểm tra quy tắc mã, mã đã tồn tại và phạm vi được giao trên công cụ của dự án.

| Đối tượng | Mã minh họa | Mô tả |
|---|---|---|
| Company code có sẵn | C100 | Đơn vị kế toán của tình huống |
| Sales organization mới theo bài | S1AB | Tổ chức bán hàng A |
| Distribution channel | D1 | Bán trực tiếp |
| Distribution channel | W1 | Bán buôn |
| Division | P1 | Sản phẩm |
| Division | S1 | Dịch vụ |
| Plant có sẵn | P1AB | Nguồn đáp ứng hàng hóa |

Không dùng các mã của bài để ghi đè cấu trúc có sẵn của người khác. Với môi trường đào tạo dùng chung, người phụ trách phải phân bổ mã và quyền thay đổi.

### 3.2. Lập ma trận sales area hợp lệ

| Sales organization | Distribution channel | Division | Kết luận thiết kế |
|---|---|---|---|
| S1AB | D1 | P1 | Cho phép |
| S1AB | D1 | S1 | Cho phép |
| S1AB | W1 | P1 | Cho phép |
| S1AB | W1 | S1 | Không đưa vào cấu trúc được phép của tình huống |

Có hai kênh và hai division nên có thể hình dung bốn tổ hợp, nhưng yêu cầu chỉ cần ba. Không tự tạo toàn bộ tích các mã chỉ vì công cụ cho phép.

SAP nêu việc thiết lập sales area giúp loại những tổ hợp không mong muốn hoặc không khả thi. [SAP Help — Sales Area](https://help.sap.com/docs/SAP_ERP/a428aae377ba4a1199c3ecc8b7f5f33d/6f8bc95360267214e10000000a174cb4.html).

Đây là ví dụ thiết kế phạm vi tổ chức, không thay thế mọi kiểm soát sản phẩm. Nếu doanh nghiệp còn muốn giới hạn một vật tư hoặc một loại chứng từ cụ thể trong một sales area hợp lệ, cần đánh giá thêm quy tắc và dữ liệu tương ứng.

### 3.3. Giữ rõ quan hệ với kế toán và nguồn hàng

```mermaid
flowchart TD
    CC[Company code C100] --> SO[Sales organization S1AB]
    CC --> PL[Plant P1AB]
    SO --> DC1[Distribution chain S1AB D1]
    SO --> DC2[Distribution chain S1AB W1]
    DC1 --> SA1[Sales area S1AB D1 P1]
    DC1 --> SA2[Sales area S1AB D1 S1]
    DC2 --> SA3[Sales area S1AB W1 P1]
    DC1 -. Nguồn hàng được gán .-> PL
    DC2 -. Nguồn hàng được gán .-> PL
```

Sơ đồ mô tả các quan hệ của tình huống, không khẳng định division chỉ tồn tại dưới một kênh. Bảng ma trận mới là danh sách tổ hợp được phép cần đối chiếu.

Plant có thể phục vụ nhiều distribution chain theo thiết kế. Trong các quy trình khác, sales organization và plant có thể thuộc các company code khác nhau, dẫn đến yêu cầu xử lý liên công ty. Không tự coi đó là lỗi cấu trúc hoặc tự áp dụng luồng bán trong cùng công ty. [SAP Help — Link between Sales and Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/898ac95360267214e10000000a174cb4.html).

Bài này dùng cùng C100 để tập trung vào thiết lập cơ bản.

## 4. Chuẩn bị trước khi cấu hình

Functional cần có những đầu vào sau:

1. Danh sách sales organization cùng company code chịu trách nhiệm.
2. Danh sách kênh, division và ý nghĩa của từng mã.
3. Ma trận sales area được phép, kể cả tổ hợp cố ý không tạo.
4. Plant đáp ứng cho các distribution chain khi quy trình có hàng hóa.
5. Quyết định về dữ liệu dùng riêng hoặc tham chiếu dùng chung.
6. Danh sách ứng dụng, môi trường và cách chuyển thay đổi của dự án.
7. Bộ dữ liệu mẫu và tiêu chí kiểm thử.

Cần xác nhận edition, release và công cụ cấu hình. Các bước bằng IMG trong Private Edition hoặc on-premise không được mặc định áp dụng nguyên vẹn cho Public Edition.

Nếu công cụ dùng cấu trúc tổ chức đã được xác nhận hoặc nội dung chuẩn đã triển khai, phải kiểm tra điều kiện thay đổi. Không coi việc tạo mã tổ chức như dữ liệu giao dịch có thể thử, xóa rồi tạo lại tùy ý.

## 5. Trình tự thiết lập theo kết quả nghiệp vụ

Trình tự dưới đây mô tả quan hệ phụ thuộc. Tên hoạt động và cách thao tác cụ thể cần theo công cụ, release và giai đoạn của dự án.

### Bước 1: Định nghĩa sales organization

Tạo hoặc chuẩn bị S1AB với mô tả và các thông tin cần thiết theo công cụ. Nếu dùng cách sao chép một đơn vị mẫu trong môi trường hỗ trợ, phải kiểm tra những giá trị và quan hệ được mang theo.

Sao chép không đồng nghĩa tất cả thiết lập của đơn vị nguồn đều phù hợp. Functional cần ghi rõ phần được kế thừa và phần cần điều chỉnh, thay vì chỉ đổi mã và tên.

### Bước 2: Gán sales organization cho company code

Gán S1AB cho C100. Đối chiếu với chủ nghiệp vụ và tài chính để xác nhận đúng đơn vị kế toán của hoạt động bán.

Không chọn company code chỉ vì có sẵn dữ liệu mẫu. Đây là quan hệ tổ chức ảnh hưởng luồng kế toán, không phải tùy chọn tạm để vượt lỗi kiểm thử.

### Bước 3: Định nghĩa distribution channel và division

Chuẩn bị D1, W1, P1 và S1 theo ma trận. Kiểm tra các mã có được tái sử dụng trong cấu trúc khác không và ý nghĩa có nhất quán không.

Một mã dùng chung cần giữ ý nghĩa ổn định. Ví dụ, nếu D1 là bán trực tiếp trong một sales organization nhưng bị hiểu là bán xuất khẩu trong một tổ chức khác, báo cáo và hỗ trợ sẽ khó đọc, dù hệ thống vẫn có thể cho phép những tổ hợp kỹ thuật đó.

### Bước 4: Gán kênh và division cho sales organization

Thiết lập quan hệ:

```text
S1AB → D1
S1AB → W1
S1AB → P1
S1AB → S1
```

Các gán cặp là điều kiện của cấu trúc, chưa tự chứng minh mọi bộ ba đã được tạo hoặc cho phép. Cần tiếp tục kiểm tra sales area cụ thể.

### Bước 5: Thiết lập ba sales area được phép

Tạo hoặc xác nhận:

```text
S1AB / D1 / P1
S1AB / D1 / S1
S1AB / W1 / P1
```

Đối chiếu danh sách thực tế với ma trận. Không đưa `S1AB / W1 / S1` vào phạm vi của bài.

Khi một tổ hợp không xuất hiện trong dữ liệu chủ, không chỉ kiểm tra sales organization, kênh và division riêng lẻ. Cần kiểm tra bộ ba đã được thiết lập và khả năng duy trì trong đúng môi trường.

### Bước 6: Gán plant cho distribution chain của hàng hóa

Trong tình huống, P1AB cần có quan hệ phù hợp với `S1AB / D1` và `S1AB / W1` để thực hiện luồng hàng hóa. Đây là gán theo sales organization và distribution channel, không phải tự động có chỉ vì plant và sales organization cùng company code.

Thiết lập này chưa tự xác định đầy đủ plant cho mọi dòng đơn bán. Plant thực tế còn phụ thuộc dữ liệu và quy tắc xác định của quy trình; cần kiểm tra kết quả trên chứng từ.

### Bước 7: Kiểm tra phụ thuộc để chạy giao dịch

Cấu trúc bán hàng không tự chuẩn bị:

- Dữ liệu khách hàng theo sales area và kế toán theo company code khi cần.
- Dữ liệu bán hàng của vật tư theo distribution chain.
- Dữ liệu plant và tồn hoặc khả năng đáp ứng theo bài.
- Quy tắc và bản ghi điều kiện giá.
- Phân quyền của người thực hiện.
- Điểm xuất hàng và thiết lập logistics liên quan.
- Quy tắc hóa đơn, xác định tài khoản và các phụ thuộc kế toán trong phạm vi.

Chỉ bổ sung những phần cần cho mục tiêu kiểm thử; ghi rõ phần nào đã được lớp hoặc dự án cung cấp sẵn.

## 6. Áp dụng trình tự trên từng môi trường cấu hình

### 6.1. Môi trường sử dụng IMG

Ở hệ thống dùng IMG, các hoạt động định nghĩa và gán được tổ chức trong Enterprise Structure. Các tên thường gặp gồm Define Sales Organization, Define Distribution Channel, Assign Sales Organization to Company Code, Assign Distribution Channel to Sales Organization, Assign Division to Sales Organization và Set Up Sales Area.

Division nằm trong phần định nghĩa liên quan Logistics General ở các cấu trúc IMG tương ứng; không nên giả định tất cả đối tượng đều nằm trong cùng một nhánh Sales and Distribution. Hãy tìm theo hoạt động đúng trên release dự án.

Một trình tự làm việc phù hợp là:

1. Mở môi trường cấu hình được giao.
2. Tra hoạt động theo tên và tài liệu hệ thống.
3. Kiểm tra đối tượng trước khi sửa.
4. Tạo hoặc gán đúng phạm vi đã thống nhất.
5. Lưu theo cơ chế ghi nhận thay đổi của dự án.
6. Đọc lại các đơn vị và quan hệ.
7. Chuyển qua môi trường kiểm thử theo quy trình, rồi xác minh lại.

Không cần học thuộc nhiều transaction code để hiểu cấu trúc. Mục tiêu là biết kết quả của mỗi hoạt động và bằng chứng cho thấy quan hệ đã được thiết lập đúng.

### 6.2. Public Edition và CBC

Với Public Edition dùng SAP Central Business Configuration, cần làm việc theo hoạt động thiết lập cấu trúc tổ chức và quan hệ được cung cấp trong ngữ cảnh của dự án. SAP mô tả sales organization, distribution channel và division trong mô hình này. [SAP Help — Sales Organization in CBC](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/dcc34e55aa0c4444a14ba8e969b88561.html?locale=en-US).

Cần xác định workspace, phạm vi, quốc gia, hệ thống đích và trạng thái cấu trúc. Danh sách đơn vị hoặc quan hệ có thể phụ thuộc phạm vi đã chọn. Không dùng một đường dẫn của tài liệu cũ để suy rằng hoạt động phải luôn có ở cùng vị trí.

Trước khi xác nhận hoặc triển khai cấu trúc, kiểm tra mã, tên và mọi quan hệ của ma trận. Sau khi triển khai hoặc chuyển thay đổi, kiểm tra trạng thái và kết quả ở môi trường đích; không mặc định việc lưu tại một điểm đã áp dụng đồng thời cho mọi hệ thống.

## 7. Chuẩn bị dữ liệu chủ theo đúng mức tổ chức

### 7.1. Khách hàng: sales area khác company code

Một business partner khách hàng có phần dữ liệu chung và các phần theo vai trò, phạm vi tổ chức. Dữ liệu kế toán theo company code phục vụ công nợ; dữ liệu theo sales area phục vụ quan hệ bán hàng, giao hàng và hóa đơn trong ngữ cảnh đó. [SAP Learning — Master Data in Sales](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/using-master-data-in-sales_a0aa80d2-c28a-4159-95fb-e7669b21f282).

Trong bài, khách CUST-A được chuẩn bị cho `S1AB / D1 / P1`; khách CUST-B cho `S1AB / W1 / P1`. Nếu muốn cùng một khách dùng ở cả hai sales area, cần duy trì hoặc tham chiếu dữ liệu theo thiết kế được hỗ trợ.

Tồn tại mã khách hàng ở mức chung không tự chứng minh khách đã đủ điều kiện bán tại mọi sales area. Ngược lại, một lỗi ở dữ liệu khách hàng không nhất thiết có nghĩa cấu trúc tổ chức chưa được tạo.

### 7.2. Vật tư: distribution chain và plant

Dữ liệu bán hàng của vật tư có phần theo tổ hợp sales organization và distribution channel, cùng các dữ liệu theo plant phục vụ thực hiện. Không nên nói toàn bộ vật tư được “mở rộng theo sales area” rồi bỏ qua mức dữ liệu thực tế. [SAP Learning — Organizational Units and Master Data in Sales](https://learning.sap.com/courses/executing-basic-erp-processes-with-sap-s-4hana/using-organizational-units-and-master-data-in-sap-s-4hana-sales).

Vật tư MAT-A bán qua hai kênh cần có dữ liệu phù hợp với `S1AB / D1` và `S1AB / W1`, hoặc cơ chế tham chiếu được thiết kế. Cần kiểm tra division của vật tư và cách xử lý dòng hàng theo quy tắc của bài.

### 7.3. Giá không được sinh ra chỉ bằng mã kênh

Nếu bán trực tiếp và bán buôn có hai mức giá, phải chuẩn bị dữ liệu điều kiện và quy tắc xác định tương ứng. Sales area tham gia ngữ cảnh xác định giá nhưng không phải yếu tố duy nhất của toàn bộ quá trình.

Ví dụ, việc xác định pricing procedure còn xét những thành phần khác như customer pricing procedure và document pricing procedure trong mô hình phù hợp. SAP mô tả tổ hợp này khi xử lý lỗi kích hoạt cấu trúc mới. [SAP KBA 3045906 — Pricing Procedure Assignment](https://userapps.support.sap.com/sap/support/knowledge/en/3045906).

Do đó, “giá bằng 0” sau khi tạo sales area chưa đủ để kết luận cấu trúc bị sai. Cần kiểm tra giá, ngày hiệu lực, đơn vị, tiền tệ và các thành phần xác định liên quan.

## 8. Cân nhắc common distribution channel và common division

Một số môi trường hỗ trợ sử dụng kênh hoặc division tham chiếu để giảm công việc duy trì dữ liệu. Phải phân biệt cơ chế này với việc xóa bỏ sales area.

Ví dụ, kênh W1 có thể được thiết kế tham chiếu một phần dữ liệu từ D1 nếu doanh nghiệp thực sự không cần tách phần dữ liệu đó. Khi đó, các giao dịch vẫn có thể mang kênh W1, nhưng dữ liệu được tìm theo quan hệ tham chiếu đã thiết lập.

SAP mô tả common distribution channel và common division như cách giảm duy trì dữ liệu chủ; việc tham chiếu có thể khiến các kênh không được duy trì độc lập như trước. [SAP Community — Common Channels and Divisions](https://community.sap.com/t5/technology-blog-posts-by-sap/how-to-define-common-distribution-channels-and-divisions-for-faster-master/ba-p/13491963).

Trước khi dùng, cần hỏi:

- Dữ liệu nào thật sự giống nhau và dữ liệu nào phải tách?
- Tham chiếu áp dụng cho khách hàng, vật tư hoặc điều kiện nào trong môi trường đó?
- Các kênh có cần giá riêng, điều kiện thương mại riêng hoặc chủ dữ liệu riêng không?
- Ca kiểm thử nào chứng minh dữ liệu đã được lấy từ nguồn mong muốn?

Không bật tham chiếu chỉ để vượt thông báo thiếu dữ liệu của một ca kiểm thử. Nếu bài cần chứng minh giá trực tiếp và bán buôn khác nhau, phải thiết kế dữ liệu và tham chiếu để không làm mất khác biệt đó.

## 9. Kiểm thử cấu trúc theo nhiều lớp

### 9.1. Lớp 1: đọc lại đơn vị và quan hệ

Đối chiếu hệ thống với ma trận thiết kế:

| Hạng mục | Kết quả cần thấy |
|---|---|
| Sales organization S1AB | Có mô tả và thuộc C100 theo bài |
| Kênh D1, W1 | Có quan hệ được phép với S1AB |
| Division P1, S1 | Có quan hệ được phép với S1AB |
| Sales area | Có đúng ba tổ hợp của bài |
| Tổ hợp W1/S1 | Không nằm trong danh sách được phép của tình huống |
| Plant P1AB | Có quan hệ với hai distribution chain hàng hóa đã chọn |

Lưu bằng chứng và trạng thái triển khai tại môi trường đích. Có các mã đơn vị riêng lẻ chưa đủ để đánh dấu lớp này đạt.

### 9.2. Lớp 2: dữ liệu chủ và quyền

Kiểm tra khách theo sales area, vật tư theo distribution chain, plant và quyền cần để thực hiện. Nếu thiếu một phần, ghi rõ lỗi dữ liệu hoặc quyền, tránh sửa cấu trúc mà không có căn cứ.

Cấu trúc sales area không tự cấp quyền cho người dùng. Quyền theo phạm vi phải được thiết kế và kiểm thử riêng theo mô hình hệ thống.

### 9.3. Lớp 3: giao dịch thử nghiệm

Dùng các ca độc lập:

| Ca | Tình huống | Kết quả mong đợi |
|---|---|---|
| TC-01 | Bán sản phẩm tại S1AB/D1/P1 | Tổ hợp được chấp nhận khi đủ dữ liệu và điều kiện |
| TC-02 | Bán dịch vụ tại S1AB/D1/S1 | Tổ hợp hợp lệ; chỉ đánh giá trong phạm vi chức năng dịch vụ đã chuẩn bị |
| TC-03 | Bán sản phẩm tại S1AB/W1/P1 | Tổ hợp được chấp nhận khi đủ dữ liệu và điều kiện |
| TC-04 | Chọn S1AB/W1/S1 | Không được sử dụng như sales area hợp lệ của tình huống |
| TC-05 | Khách chỉ có dữ liệu ở D1/P1 được dùng tại W1/P1 chưa được chuẩn bị | Phát hiện thiếu dữ liệu hoặc quan hệ tham chiếu theo thiết kế |
| TC-06 | Plant chưa có quan hệ với distribution chain cần dùng | Phát hiện thiếu điều kiện thực hiện; không tự coi cùng company code là đủ |
| TC-07 | Người dùng không có quyền ở phạm vi được thử | Kiểm soát quyền hoạt động theo thiết kế |

Ca âm nên thực hiện trên dữ liệu hoặc môi trường thử nghiệm được chuẩn bị, không xóa quan hệ dùng chung chỉ để tạo lỗi.

### 9.4. Ví dụ giá khác nhau theo kênh

Giả định MAT-A thuộc nhóm sản phẩm P1; hai ca bán độc lập đều có lượng 2 đơn vị. Giá thuần trực tiếp là 1.200.000 VND/đơn vị; bán buôn là 1.000.000 VND/đơn vị. Không thuế, không chiết khấu hoặc phí khác. Dữ liệu giá và cơ chế xác định đã được chuẩn bị đúng cho bài.

```text
Ca trực tiếp: 2 × 1.200.000 = 2.400.000 VND
Ca bán buôn: 2 × 1.000.000 = 2.000.000 VND
Chênh lệch giá trị thuần giữa hai ca: 400.000 VND
```

Cần lưu sales area của từng đơn và dữ liệu giá thực tế. Không tạo hai đơn trong cùng kênh rồi chỉ đổi tên mô tả để coi là hai ca kênh khác nhau.

Đơn bán được tạo chưa tự phát sinh doanh thu kế toán. Nếu bài tiếp tục đến giao hàng và hóa đơn, cần kiểm tra nguồn hàng, chứng từ sau, company code và bút toán tương ứng theo luồng được thiết kế. Không đòi hỏi bút toán doanh thu chỉ từ bước lưu đơn.

## 10. Chẩn đoán khi cấu trúc mới chưa chạy được

| Hiện tượng | Hướng kiểm tra |
|---|---|
| Không thấy sales area cần chọn | Kiểm tra bộ ba thực tế, trạng thái triển khai, môi trường và quyền |
| Có đủ sales organization, kênh và division nhưng không dùng được | Kiểm tra các gán cặp và tổ hợp sales area; không chỉ sự tồn tại của mã |
| Khách không dùng được trong tổ hợp hợp lệ | Kiểm tra dữ liệu khách theo sales area, trạng thái và cơ chế tham chiếu nếu có |
| Vật tư không được chấp nhận ở kênh mới | Kiểm tra dữ liệu bán của distribution chain, trạng thái và thuộc tính liên quan |
| Không xác định đúng plant | Kiểm tra quan hệ distribution chain/plant và nguồn xác định trên dòng hàng |
| Giá không có hoặc khác kỳ vọng | Kiểm tra dữ liệu giá, hiệu lực, tham chiếu và quy tắc xác định; không chỉ tên kênh |
| Không tạo được giao hàng | Kiểm tra điều kiện giao hàng, dữ liệu plant, điểm xuất và phần logistics của quy trình |
| Không chuyển được kế toán sau hóa đơn | Kiểm tra lỗi cụ thể, company code, dữ liệu kế toán và xác định tài khoản trong phạm vi |
| Thay đổi đã lưu nhưng môi trường kiểm thử chưa thấy | Kiểm tra cách triển khai hoặc chuyển thay đổi và các phụ thuộc |

Thông báo là đầu mối điều tra, chưa phải kết luận nguyên nhân. Giữ khóa chứng từ, sales area, môi trường và các dữ liệu liên quan khi chuyển vấn đề giữa nhóm SD, MM, FI hoặc nhóm kỹ thuật.

## 11. Hồ sơ bàn giao cấu hình

Một hồ sơ gọn cần có:

- Mục tiêu nghiệp vụ và lý do chọn cấu trúc.
- Danh sách mã, mô tả và chủ sở hữu quyết định.
- Quan hệ sales organization/company code.
- Ma trận sales area được phép và tổ hợp cố ý không tạo.
- Quan hệ distribution chain/plant trong phạm vi.
- Quyết định dùng chung hoặc tách dữ liệu và các tham chiếu nếu có.
- Hoạt động cấu hình thực tế, môi trường sửa và cách chuyển.
- Bộ dữ liệu mẫu, ca kiểm thử và bằng chứng.
- Phần phụ thuộc đã có sẵn, phần còn thiếu và giới hạn phạm vi.

Khi thay đổi một cấu trúc đã có giao dịch, cần đánh giá ảnh hưởng trước khi thực hiện. Không dùng thao tác đổi hoặc gán lại như cách sửa tạm một ca kiểm thử khi chưa rõ tác động đến dữ liệu và chứng từ hiện hữu.

## 12. Bài tập tự kiểm tra

### Đề bài

Dùng tình huống C100 và S1AB. Kênh D1 được bán sản phẩm P1 và dịch vụ S1; W1 chỉ bán sản phẩm P1. Plant P1AB thuộc C100 và cung cấp hàng cho cả D1 và W1.

Nhóm cấu hình đã tạo S1AB, D1, W1, P1 và S1, nhưng chỉ gán kênh và division cho S1AB. Nhóm chưa xác nhận danh sách sales area. Khách CUST-A mới có dữ liệu tại S1AB/D1/P1. MAT-A có dữ liệu bán tại S1AB/D1; chưa có quyết định dùng tham chiếu cho W1.

Hãy trả lời:

1. Cần bao nhiêu sales area theo yêu cầu, và gồm những bộ nào?
2. Vì sao năm mã đã tồn tại và các gán cặp chưa đủ để kết luận cấu trúc hoàn tất?
3. Để bán MAT-A cho CUST-A ở W1/P1, cần kiểm tra hoặc chuẩn bị những gì?
4. Cùng company code có tự làm P1AB trở thành nguồn hợp lệ cho mọi kênh không?
5. Nếu đơn đã lưu nhưng chưa có doanh thu kế toán, có đủ căn cứ nói cấu trúc bị sai không?
6. Với giá và lượng ở mục 9.4, hai ca phải có giá trị thuần bao nhiêu và cần giữ bằng chứng gì?

### Gợi ý tự đối chiếu

**Câu 1:** Có ba sales area: S1AB/D1/P1, S1AB/D1/S1 và S1AB/W1/P1. Không tạo S1AB/W1/S1 trong phạm vi tình huống.

**Câu 2:** Cần kiểm tra bộ ba sales area được phép, quan hệ với company code, các phụ thuộc và trạng thái ở môi trường đích. Việc từng mã tồn tại hoặc từng cặp đã gán không tự chứng minh một tổ hợp cụ thể đã được thiết lập và dùng được.

**Câu 3:** Cần xác nhận sales area W1/P1 đã có; chuẩn bị dữ liệu khách và vật tư đúng mức hoặc cơ chế tham chiếu được duyệt; kiểm tra giá, plant, quyền, trạng thái và các điều kiện của quy trình. Không bật common channel chỉ để bỏ qua phần thiết kế dữ liệu chưa quyết định.

**Câu 4:** Không. Cần quan hệ phù hợp của plant với sales organization và distribution channel, cùng dữ liệu và quy tắc xác định plant. Cùng company code chỉ là một phần quan hệ tổ chức.

**Câu 5:** Chưa đủ căn cứ. Lưu đơn bán chưa tự ghi nhận doanh thu. Cần xác định bước nghiệp vụ nào được thiết kế tạo bút toán và kiểm tra khi luồng tới bước đó.

**Câu 6:** Trực tiếp là 2.400.000 VND; bán buôn là 2.000.000 VND; chênh 400.000 VND theo giả định. Giữ sales area, khách, vật tư, số lượng, đơn vị tính, dữ liệu giá và kết quả của từng đơn độc lập. Không dùng tổng của hai ca làm giá trị một đơn.

## 13. Tiêu chí hoàn thành

Thiết lập đạt mục tiêu khi các mã và quan hệ đúng ma trận, dữ liệu chủ được chuẩn bị ở đúng mức tổ chức, ca được phép hoạt động và ca bị loại được kiểm soát theo thiết kế. Bằng chứng phải chỉ ra sales area thực tế cùng kết quả giao dịch, đồng thời phân biệt phần đã kiểm thử với các phụ thuộc chưa nằm trong phạm vi.

Khi đó, cấu trúc bán hàng trở thành nền tảng rõ ràng để tiếp tục thiết kế giá, thực hiện logistics, ghi nhận tài chính và phân tích kết quả xuyên phân hệ.
