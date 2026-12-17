# Chọn CDS chuẩn hoặc yêu cầu mở rộng có kiểm soát

> Ưu tiên CDS chuẩn khi nó đáp ứng đúng hợp đồng dữ liệu và được phép dùng theo đường tiêu thụ đã chọn, không chỉ vì tên trường hoặc số tổng trông phù hợp. Chỉ yêu cầu mở rộng sau khi đã xác định khoảng thiếu có bằng chứng, nơi bổ sung phù hợp và các ca nghiệm thu bảo vệ số liệu, quyền truy cập và khả năng nâng cấp.

## Mục tiêu học tập

- Phân biệt thiếu trường thật sự với sai bộ lọc, sai cách tổng hợp, thiếu quyền hoặc dữ liệu chưa đến.
- Chọn điểm dùng CDS dựa trên edition, release, phạm vi phát hành, supported capabilities và consumer cụ thể.
- Lập phiếu yêu cầu mở rộng chứa grain, khóa, nguồn, ngữ nghĩa, quyền, chủ sở hữu và cổng chấp nhận.
- Kiểm chứng rằng phần bổ sung không nhân dòng, đổi dấu, đổi tập chứng từ hoặc làm lộ dữ liệu của CDS chuẩn.
- Quyết định giữ chuẩn, bổ sung ở lớp tiêu thụ, tạo nội dung tùy chỉnh hoặc hoãn triển khai theo bằng chứng hiện có.

## 1. Bắt đầu từ sản phẩm cần bàn giao, không từ ý định viết một view mới

Một đề nghị như “thêm chi phí vào CDS doanh thu” có thể chứa nhiều yêu cầu khác nhau: thêm cột vào danh sách chứng từ, tạo một measure mới ở cấp công ty–kỳ, đưa dữ liệu sang kho hoặc kết hợp với nguồn vận hành ngoài SAP. Các đầu ra này không có cùng grain, quyền, cách cập nhật hay điều kiện phát hành.

Trước khi chọn giải pháp, ghi một hợp đồng ngắn cho từng đầu ra:

| Thành phần | Câu hỏi phải trả lời | Ví dụ trong bài |
|---|---|---|
| Quyết định nghiệp vụ | Người dùng cần quyết định gì? | Theo dõi doanh thu đã ghi sổ và phần sau chi phí giao hàng |
| Tập sự kiện | Dòng nào được chọn, dòng nào bị loại? | Dòng tài khoản doanh thu đã posted; giữ chứng từ đảo và điều chỉnh theo dấu |
| Grain | Một dòng hoặc một ô đại diện cho gì? | Dòng hạch toán nguồn; đầu ra công ty × kỳ × tiền tệ |
| Khóa | Nhận diện và truy ngược bằng thành phần nào? | Nguồn, client, công ty, năm tài chính, ledger, chứng từ và dòng |
| Measure | Công thức, dấu và đơn vị là gì? | Doanh thu = đối dấu FI signed đúng một lần; đơn vị VND |
| Thời gian | Dùng ngày nào, trạng thái nào, mốc đọc nào? | Kỳ hạch toán 11; bản nguồn R0 đã xác nhận |
| Consumer | Đọc ở đâu, theo cơ chế nào? | Báo cáo chuẩn trong nguồn hoặc mô hình kho phục vụ SAC |
| Quyền | Ai được xem tổng, dòng và chứng từ nguồn? | U-A chỉ công ty A; U-0 không được tập bảo vệ |
| Bằng chứng | Dùng gì để biết đầu ra đạt? | Tập khóa, số dòng, subtotal, số tổng và thử quyền |

Không dùng tên chung “lợi nhuận” cho một phép tính mới chỉ trừ chi phí giao hàng khỏi doanh thu. Nếu chưa tính đủ các khoản và quy tắc ghi nhận, đặt tên phản ánh đúng phạm vi, chẳng hạn **doanh thu sau chi phí giao hàng được duyệt**. Tên sai dễ khiến một kết quả số học đúng bị sử dụng sai mục đích.

Một trường không xuất hiện trên báo cáo chưa chứng minh nó thiếu trong CDS. Cần phân biệt trường chưa được chọn, trường không được consumer hỗ trợ, trường không có giá trị ở các bản ghi đã chọn và trường chưa được phát hành cho cách sử dụng dự kiến. Cũng không lấy việc mở được Data Preview bằng tài khoản kỹ thuật làm bằng chứng rằng người dùng báo cáo được phép thấy cùng dữ liệu.

## 2. Sáu cổng kiểm tra trước khi tái sử dụng CDS chuẩn

### 2.1. Khóa đúng hệ thống và danh tính đối tượng

Ghi edition, release và mức cập nhật thực tế; ghi tên kỹ thuật của CDS, các phần tử sử dụng, công cụ quan sát và người có quyền kiểm tra. Chọn tài liệu tương ứng trong SAP Help. Một trang về Public Edition không chứng minh tính sẵn có của một extension point trong Private Edition hoặc hệ on-premise khác phiên bản.

Bài này dùng các nhãn `OBJ-R`, `OBJ-Q` và `OBJ-E` cho ứng viên giả định. Chúng không phải tên CDS thật của SAP. Trong dự án thật phải thay bằng đối tượng đã xác minh; không tạo tên `I_...` hoặc `C_...` có vẻ hợp lệ rồi coi đó là nguồn chuẩn.

### 2.2. Phạm vi phát hành phải khớp cách dùng

Đối với Public Edition, C1 có thể bao gồm phạm vi key user, cloud development hoặc cả hai. Nhìn thấy nhãn Released chưa đủ để suy rằng được dùng trong mọi công cụ. [SAP — Stability Contract for System-Internal Use (C1)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/b6fe6846e9c7488e8c7e6d4289918fe3.html) cũng nêu điều kiện landscape cho developer extensibility. Đây là một cổng lựa chọn, không phải giấy phép bỏ qua quyền hoặc consumer.

Kiểm cả trường và association thực sự cần dùng. Nếu trường bổ sung chưa có bằng chứng về phạm vi phát hành hoặc khả năng tiêu thụ, ghi rõ trạng thái **chưa chứng minh**; không suy từ việc view gốc được phát hành. Lưu kết quả kiểm tra theo đúng release để lần nâng cấp sau có thể so lại.

### 2.3. Capability cho biết mục đích thích hợp, không thay toàn bộ hợp đồng

Supported capabilities và modeling pattern giúp chọn CDS theo ngữ cảnh sử dụng. Có thể tra chúng trong View Browser theo hướng dẫn [SAP — Supported Capabilities for CDS Views](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0bebd08dffca45afa67b1f751199afd0/6a6ff32b25dd473080e6aeddbefecfca.html). Không coi capability là bằng chứng rằng kết quả thực tế đã đúng grain, quyền và hiệu năng của yêu cầu.

Trong luồng tạo Custom CDS Views, SAP khuyến nghị ưu tiên nguồn modeling và association target phù hợp. Tài liệu [Creating Custom CDS Views](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/b0000072fe994d7b9d5e015adf066059.html?locale=en-US&state=PRODUCTION&version=2602.500) mô tả việc xây nội dung từ nguồn được phát hành hoặc nội dung tùy chỉnh hiện có. Vì vậy, “công cụ cho chọn nguồn” và “nguồn phù hợp cho thiết kế” là hai câu hỏi cần ghi riêng.

### 2.4. Ngữ nghĩa và độ phủ dữ liệu phải đúng

Lập bảng ánh xạ trường nguồn → ý nghĩa nghiệp vụ → phần tử đầu ra. Tối thiểu phải kiểm:

- Loại sự kiện: doanh thu FI đã ghi sổ hay giá trị thuần Billing; không gộp hai tập thành cùng một fact tiền.
- Grain và khóa: header, item Billing, dòng FI, công ty–kỳ hoặc snapshot.
- Dấu và tiền tệ: FI signed khác số trình bày kinh doanh; amount phải đi với currency role và mã tiền.
- Thời gian: Posting Date, Document Date, kỳ tài chính và mốc nạp không thay thế nhau.
- Quan hệ: số đối tác thực sự trên từng khóa, ngôn ngữ và khoảng hiệu lực nếu có.
- Ngoại lệ: không khớp master, thiếu ánh xạ, chứng từ đảo, trạng thái chưa rõ và bản đến muộn.

Thêm một association để lấy cột mô tả có thể làm thay đổi số tiền nếu mỗi dòng fact khớp nhiều đối tác. Chỉ thêm một cột không có nghĩa thay đổi đó vô hại.

### 2.5. Đường trích xuất là cổng độc lập

Một CDS đang dùng tốt trong báo cáo không tự trở thành extractor phù hợp. Nếu cần chuyển dữ liệu sang BW/4HANA hoặc Datasphere, kiểm đối tượng nguồn, kịch bản extraction, connection và loại nạp được hỗ trợ ở đúng phiên bản. [SAP — Data Extraction](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/2f8f8f549ab4472b97b7f90a0ee28291.html) có hướng dẫn riêng cho kịch bản Data Extraction của Custom CDS Views. Không lấy kịch bản External API, analytical query hoặc một lần full load thành công để hứa có delta.

Tài liệu được dẫn quy định **custom CDS tạo bằng kịch bản Data Extraction của app Custom CDS Views chỉ hỗ trợ full-load, không hỗ trợ delta**. Đây là giới hạn của chính kịch bản ấy, không phải kết luận rằng mọi CDS chuẩn SAP đều không có delta. Nếu yêu cầu bắt buộc delta, phải tìm và xác minh một nguồn cùng đường tích hợp khác được hỗ trợ; không ghi delta là cổng có thể mở chỉ bằng cấu hình thêm cho kịch bản full-only này.

Nếu mới có bằng chứng cho initial/full, ghi phạm vi đó. Lựa chọn lịch chạy tạm thời phải được đánh giá về thời gian, tải nguồn và đối chiếu; không đổi tên full thành delta để đáp ứng yêu cầu trên giấy.

### 2.6. Quyền và vòng đời phải được kiểm riêng

Với business service trong developer extensibility tiêu thụ đối tượng đọc có bảo vệ, SAP có hướng dẫn cấp quyền đọc riêng. Tham khảo [Providing Read Access to a Business Service That Consumes Released Objects](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6aa39f1ac05441e5a23f484f31e477e7/993c8fc86d3c4d8687688d74577fb6a5.html). Không suy rằng quyền nguồn tự trở thành quyền của mọi service, bản sao kho hoặc báo cáo SAC.

Kiểm trạng thái vòng đời và successor trước khi tạo nội dung mới. [SAP — Lifecycle of a Released CDS View](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/a83833b222a34414998d74fff2e86a34.html?locale=en-US) khuyến nghị tránh tạo nội dung mới trên phần đã deprecated và chuyển nội dung hiện có sang successor phù hợp. Không thay successor chỉ bằng đổi tên: tập khóa, công thức, quyền và dữ liệu phải có bộ hồi quy.

## 3. Chọn nơi thay đổi theo bản chất khoảng thiếu

| Phương án | Phù hợp khi | Điều không được suy diễn | Đầu ra cần nghiệm thu |
|---|---|---|---|
| Dùng chuẩn, sửa selection hoặc layout | Nguồn đã có đủ dữ liệu và ngữ nghĩa; đang dùng sai biến/cột | Không phải mọi chênh lệch đều cần CDS mới | Bộ lọc hữu hiệu và kết quả theo đúng người dùng |
| Dùng nguồn chuẩn khác | Ứng viên hiện tại sai grain hoặc mục đích; có nguồn tốt hơn | Tên gần giống hoặc total khớp không chứng minh tương đương | Phiếu so sánh nguồn và bộ hồi quy |
| Custom CDS bằng key user | Cần mô hình được công cụ hỗ trợ trên nguồn phù hợp | Chọn được trong app không tự cho phép mọi association hoặc cách expose | Grain/khóa/công thức/quyền của nội dung mới |
| Developer extensibility | Yêu cầu vượt khả năng key user và có công cụ, phạm vi phát hành, landscape phù hợp | Không được dựa tùy ý vào đối tượng nội bộ không có hợp đồng cần thiết | Thiết kế, phụ thuộc, dịch vụ và kiểm thử riêng |
| Bổ sung ở kho hoặc mô hình phân tích | Nguồn chuẩn đủ fact gốc; cần kết hợp nguồn khác hoặc tổng hợp ở grain mới | Không gọi mọi tích hợp dữ liệu là side-by-side extension | Hợp đồng nạp, mô hình đích, quyền và đối chiếu |
| Side-by-side extension | Cần ứng dụng/chức năng tách khỏi lõi, dùng API/event được hỗ trợ | Không mặc nhiên đọc trực tiếp bảng hay gọi UI service như API công khai | Biên hệ thống, giao diện, vận hành và bảo vệ dữ liệu |
| Chưa thực hiện phần thiếu | Không có nguồn lịch sử hoặc quyền/capability cần thiết | Không được điền giả từ master hiện hành để làm cột trông đầy | Gap có ảnh hưởng, người xác nhận và điều kiện mở lại |

[SAP — Side-by-Side Extensibility](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/2a17a3e1525f4f46a9c5156bd2d3bc87.html?locale=en-US) mô tả hướng mở rộng trên BTP kết nối qua API hoặc event được phát hành. Hướng này không đồng nghĩa với việc tạo thêm một phép tính trong kho. Chọn giải pháp theo trách nhiệm cần tách, không theo tên nền tảng nghe rộng hơn.

Một phép tính ở SAC cũng phải giữ đúng nghĩa. Nếu doanh thu ở cấp dòng nhưng kế hoạch hoặc chi phí chỉ có một giá trị công ty–kỳ, không thể lấy một association không kiểm chứng rồi SUM tất cả. Ngược lại, nếu cần truy vết từng chứng từ, chỉ có bảng tổng hợp công ty–kỳ cũng không thay được nguồn chi tiết.

## 4. Phiếu yêu cầu mở rộng phải đủ để từ chối một thiết kế sai

Một phiếu chỉ ghi “thêm trường và giữ số tổng” chưa có khả năng nghiệm thu. Dùng một dòng cho mỗi khoảng thiếu, tách rõ hiện trạng đã đo với kỳ vọng chưa triển khai.

| Trường của phiếu | Nội dung tối thiểu |
|---|---|
| Mã và đầu ra | Một mã gap, một sản phẩm hoặc hợp đồng bị ảnh hưởng |
| Baseline | Nguồn/CDS, consumer, selection, danh tính, mốc dữ liệu và kết quả đã xác minh |
| Khoảng thiếu | Trường, tập sự kiện, grain, lịch sử hoặc quyền nào chưa đáp ứng |
| Nguồn bổ sung | Nguồn chuẩn, khóa, đơn vị, ngày hiệu lực, người chịu trách nhiệm |
| Ngữ nghĩa mới | Công thức, dấu, nhóm tổng hợp, quy tắc null/thiếu và tên chỉ tiêu |
| Hướng đề xuất | Giữ chuẩn, đổi nguồn, custom CDS, model kho hoặc chưa làm; lý do |
| Phạm vi thay đổi | Đúng object/consumer/nhóm người dùng; các phần không được thay |
| Cổng kỹ thuật | Release/capability/công cụ, kiểm quan hệ và khả năng chạy trên dữ liệu đại diện |
| Hồi quy | Các đầu vào, kỳ vọng và bằng chứng cần giữ của baseline |
| Vận hành | Theo dõi nạp lỗi, điều chỉnh, replay, nâng cấp và người tiếp nhận |
| Quyết định | Đề xuất, được chấp nhận để thử hay đã nghiệm thu; ai xác nhận và theo bằng chứng nào |

**Không biến thiếu nguồn thành yêu cầu tạo field.** Nếu cần kênh bán hàng tại ngày chứng từ nhưng chỉ có kênh hiện hành trong master, thêm một field tên `HistoricalChannel` không tạo ra lịch sử. Có thể bàn giao riêng góc nhìn theo cơ cấu hiện hành với nhãn rõ ràng nếu người có trách nhiệm chấp nhận; không ngầm đổi câu hỏi lịch sử.

Sơ đồ quyết định dưới đây là cổng lựa chọn, không phải quy trình triển khai tự động:

```mermaid
flowchart TD
    A["Chốt đầu ra và hợp đồng dữ liệu"] --> B["Kiểm nguồn chuẩn ở đúng edition và release"]
    B --> C{"Đủ dữ liệu và ngữ nghĩa?"}
    C -->|Có| D["Thử selection và consumer được phép"]
    D --> E{"Khóa, số liệu và quyền đạt?"}
    E -->|Có| F["Dùng chuẩn và lưu baseline"]
    E -->|Không| G["Khoanh vùng lỗi trước khi yêu cầu mở rộng"]
    C -->|Không| H["Lập gap và xác nhận nguồn bổ sung"]
    G --> H
    H --> I{"Có nguồn, quyền và đường dùng phù hợp?"}
    I -->|Chưa| J["Giữ phần chuẩn; chặn phần chưa chứng minh"]
    I -->|Có| K["Chọn lớp thay đổi nhỏ nhất đáp ứng hợp đồng"]
    K --> L["Thử grain, công thức, quyền và hồi quy"]
    L --> M{"Đủ bằng chứng chấp nhận?"}
    M -->|Không| J
    M -->|Có| N["Chốt phạm vi và bàn giao vận hành"]
```

## 5. Sản phẩm mẫu: giữ doanh thu 200 và mở rộng có điều kiện thành 173

### 5.1. Bối cảnh và baseline

Toàn bộ dữ liệu, mã ứng viên, người dùng và trạng thái bằng chứng trong mục này là giả định học tập; không phải kết quả kiểm thử trên tenant thật. Nhóm cần ba đầu ra riêng:

1. **R-STD:** doanh thu FI đã posted của kỳ 11, theo công ty và VND, truy được dòng nguồn.
2. **R-DELIVERY:** doanh thu sau chi phí giao hàng được duyệt của cùng công ty–kỳ; không gọi là lợi nhuận đầy đủ.
3. **R-CHANNEL:** phân tích theo kênh tại ngày chứng từ, chỉ thực hiện khi có nguồn lịch sử được xác nhận.

Hồ sơ môi trường giả định `LAB-CE` đã ghi Public Edition 2602 và landscape ba hệ thống. Điều này chỉ xác định phạm vi bài tập. Trước dự án thật phải kiểm lại tính sẵn có của công cụ, đối tượng, field và đường expose; không lấy mô tả lab để cam kết mọi khả năng của release.

Tập fact R0 đã chốt nguồn `S1`, client `100`, năm tài chính `2026`, ledger `0L`, kỳ `011`, currency role công ty và VND. Mỗi khóa dưới đây còn mang đầy đủ các thành phần chung ấy. Đơn vị trong bảng là triệu VND.

| Khóa rút gọn | Công ty | Billing tham chiếu đã xác minh trong bộ mẫu | Bản chất | FI signed REV | Doanh thu chuẩn hóa |
|---|---|---|---|---:|---:|
| J001/002 | A | B001/10 | Doanh thu | −100 | +100 |
| J002/002 | A | B002/10 | Hóa đơn ban đầu | −40 | +40 |
| J003/002 | A | X002/10, đảo B002 | Đảo đã posted | +40 | −40 |
| J004/002 | A | B003/10 | Hóa đơn thay thế | −30 | +30 |
| J005/002 | A | CM001/10 | Credit memo đã posted | +15 | −15 |
| J006/002 | B | B004/10 | Doanh thu | −60 | +60 |
| J007/002 | B | B005/10 | Doanh thu | −15 | +15 |
| J008/002 | B | B006/10 | Doanh thu | −10 | +10 |
| **Tổng** | **A+B** | **8 dòng, 8 khóa nguồn** | | **−200** | **+200** |

Các dòng này là phần REV của journal, không phải toàn bộ dòng Nợ/Có của mỗi chứng từ. Không yêu cầu riêng tập REV phải cân bằng 0; cũng không cộng toàn bộ journal cân bằng để tính doanh thu.

Kết quả kiểm tay:

```text
A = 100 + 40 − 40 + 30 − 15 = 115
B = 60 + 15 + 10             = 85
Tổng doanh thu R0            = 200
FI signed REV               = −200
Số dòng và số khóa           = 8 và 8
```

Bỏ cả J002/J003 vẫn giữ tổng 200 nhưng chỉ còn sáu khóa. Đây là bản không đạt hợp đồng truy vết dù biểu đồ tổng không đổi. Tương tự, A=125/B=75 vẫn total 200 nhưng không được nghiệm thu.

### 5.2. Bằng chứng ứng viên và kết luận sử dụng

Trong bộ mẫu, hồ sơ kiểm tra ghi:

| Ứng viên | Bằng chứng giả định đã có | Còn thiếu hoặc giới hạn | Quyết định |
|---|---|---|---|
| OBJ-R | Đủ tám dòng REV, khóa và field đã kiểm; phù hợp làm nguồn mô hình cho đường dùng được duyệt | Không có chi phí giao hàng hoặc kênh lịch sử | Giữ cho fact doanh thu, không thêm cột giả |
| OBJ-Q | Query chuẩn cho R-STD trả A = 115/B = 85/200, đúng scope người dùng | Không phải bằng chứng cho extraction hay nhập kế hoạch | Dùng cho R-STD trong phạm vi đã kiểm |
| OBJ-E | Đường initial đã được xác minh cho chính tập R0 và dữ liệu đích | Chưa có bằng chứng delta | Chỉ dùng phạm vi nạp đã thử; delta là cổng còn mở |
| EXT-HIST | Mới là yêu cầu kênh tại ngày chứng từ | Chưa có nguồn lịch sử được xác nhận | Chưa cam kết triển khai R-CHANNEL |

Các trạng thái trong bảng thuộc fixture. Trong dự án thật phải có metadata/readback và kết quả thử tương ứng trước khi ghi “đã có”. Không biến fixture thành biên bản nghiệm thu của hệ thống thật.

Nguồn chi phí `COST-CLOSE` được chủ vận hành xác nhận là **tổng chi phí giao hàng được duyệt theo công ty–kỳ–tiền tệ**, không phải một khoản trên từng dòng REV:

| Khóa chi phí | Công ty | Kỳ | Tiền tệ | Chi phí được duyệt |
|---|---|---|---|---:|
| COST-A-011 | A | 2026/011 | VND | 20 |
| COST-B-011 | B | 2026/011 | VND | 7 |
| **Tổng cùng scope** | | | | **27** |

Công thức R-DELIVERY là tổng doanh thu cùng company–period–currency trừ đúng một giá trị chi phí đã được duyệt của ô đó. Không phân bổ chi phí về chứng từ vì yêu cầu chưa có quy tắc phân bổ.

| Công ty | Doanh thu từ tám fact | Chi phí đúng grain | R-DELIVERY |
|---|---:|---:|---:|
| A | 115 | 20 | 95 |
| B | 85 | 7 | 78 |
| **Tổng** | **200** | **27** | **173** |

### 5.3. Thiết kế được chọn và thiết kế bị loại

**Được chọn để thử:** giữ R-STD và fact gốc không đổi; tập hợp doanh thu về company–period–currency trước khi đối chiếu với `COST-CLOSE` ở cùng grain trong lớp mô hình phân tích được phê duyệt. Cần kiểm con đường consumer, truy vết và quyền đích. Không cần đổi CDS nguồn chỉ để trừ một giá trị chi phí vốn không nằm ở grain dòng FI.

**Bị loại:** join bảng chi phí vào từng fact REV rồi tính `SUM(revenue - cost)`. A có năm dòng nên chi phí 20 bị trừ năm lần; B có ba dòng nên chi phí 7 bị trừ ba lần:

```text
Chi phí bị lặp A = 5 × 20 = 100; kết quả sai A = 115 − 100 = 15
Chi phí bị lặp B = 3 × 7  = 21;  kết quả sai B = 85 − 21   = 64
Tổng sai = 15 + 64 = 79; không phải 173
```

Không sửa bằng `SUM(DISTINCT cost)`. Nếu nhiều ô công ty–kỳ có cùng giá trị chi phí hợp lệ, DISTINCT theo số tiền có thể xóa một khoản cần giữ. Đúng là chốt khóa/grain và quan hệ của dữ liệu, không khử những số bằng nhau.

Ba quyết định thiết kế quan trọng:

1. **Giữ chuẩn như một baseline độc lập.** Số 200 và tám khóa vẫn phải đối chiếu được sau khi có measure 173; không đổi tên measure 173 thành “doanh thu chuẩn”.
2. **Tách grain thay vì ép phân bổ.** Chi phí công ty–kỳ được tính ở đúng ô; việc truy chi phí đến từng invoice là yêu cầu khác và cần quy tắc/phương pháp riêng.
3. **Không làm giả lịch sử.** `EXT-HIST` giữ trạng thái chưa đủ nguồn; nếu dùng tên kênh hiện hành phải tạo đầu ra khác với nhãn rõ ràng và người xác nhận riêng.

### 5.4. Phiếu quyết định hoàn chỉnh của mẫu

```yaml
request_id: EXT-REV-011
baseline:
  source_snapshot: R0
  company_scope: [A, B]
  fiscal_period: "2026/011"
  ledger: "0L"
  currency_role: company_currency
  currency: VND
  revenue_rows: 8
  revenue_distinct_keys: 8
  revenue_million_vnd: {A: 115, B: 85, TOTAL: 200}
requirements:
  R_STD: "Giữ doanh thu FI đã posted và truy được dòng nguồn"
  R_DELIVERY: "Trừ chi phí giao hàng được duyệt theo cùng company-period-currency"
  R_CHANNEL: "Theo kênh tại ngày chứng từ; chưa có nguồn lịch sử được xác nhận"
decision:
  standard_source: "Giữ OBJ-R; giữ OBJ-Q cho đường báo cáo đã kiểm"
  new_measure_location: "Lớp mô hình phân tích cùng grain công ty-kỳ-tiền tệ"
  source_cds_change: "Không yêu cầu chỉ để ghép tổng chi phí vào từng dòng FI"
  extraction_scope: "Chỉ phạm vi initial được thử; chưa chấp nhận delta"
  historical_channel: "Hoãn phần chưa đủ nguồn, không suy từ master hiện hành"
expected_delivery_measure_million_vnd: {A: 95, B: 78, TOTAL: 173}
owners:
  revenue_definition: "Chủ chỉ tiêu doanh thu"
  cost_definition_and_close: "Chủ dữ liệu COST-CLOSE"
  source_contract: "Nhóm dữ liệu SAP"
  target_model: "Nhóm phân tích dữ liệu"
  access_acceptance: "Đầu mối phân quyền và chủ dữ liệu"
acceptance_state: "Chấp nhận phương án để thử; chưa tuyên bố triển khai production"
open_gates:
  - "Bằng chứng consumer và quyền đích"
  - "Đối chiếu source-target và thời gian chạy trên dữ liệu đại diện"
  - "Đường vận hành initial, lỗi nạp và nhận lại"
  - "Nguồn lịch sử trước khi mở lại R_CHANNEL"
```

Hồ sơ có trạng thái đề xuất được chấp nhận để thử, không phải triển khai đã xong. Các tên vai trò chỉ trách nhiệm, không phải role kỹ thuật SAP có sẵn. Không tự tạo tài khoản hoặc cấp quyền chỉ dựa vào bảng này.

### 5.5. Ngoại lệ và các ca nghiệm thu giữ nguyên chuẩn

Mỗi dòng sau là một ca riêng từ baseline R0, không cộng tất cả thay đổi với nhau.

| Mã | Đầu vào hoặc thao tác | Kết quả kỳ vọng | Bằng chứng cần lưu |
|---|---|---|---|
| RG-01 | Chạy nguồn và mô hình R-STD với R0 | 8 khóa, A = 115/B = 85/200; signed −200 | Tập khóa, số dòng, subtotal và trace dấu |
| RG-02 | Tính R-DELIVERY đúng grain | A = 95/B = 78/173; cost 20/7 được dùng mỗi ô một lần | Hai bảng control và công thức |
| RG-03 | Join chi phí xuống tám dòng REV | Sai 15/64/79, phải bị phát hiện | Số lần lặp cost và grain trước/sau |
| RG-04 | Bỏ cả cặp J002/J003 | Tổng vẫn 200 nhưng 6 khóa, không đạt R-STD | Anti-join liệt kê hai khóa thiếu |
| RG-05 | Nhận lại cùng batch R0, cùng khóa/nội dung | Vẫn 8 khóa/200 và 173; không thêm sự kiện mới | Log nhận lại, current-state và control |
| RG-06 | Bỏ cost của B khỏi bản đích | R-DELIVERY toàn phạm vi chưa đủ dữ liệu; không tự cho B cost 0 | Ô thiếu, trạng thái nạp và người xác nhận |
| RG-07 | U-A chỉ được A | R-STD = 115; R-DELIVERY = 95 nếu được cấp measure; không lộ B hoặc toàn tổng | Test tổng, drill, export và truy nguồn |
| RG-08 | U-0 không được tập bảo vệ | Không lộ dữ liệu, 95/78/173 hay 115/85/200 qua đường đang nghiệm thu | Thử âm tính theo các consumer được giao |
| RG-09 | A có credit memo mới giảm 5, posted trong kỳ nhưng đến sau R0 | Bản R1 có 9 khóa; R-STD = 195; cost vẫn 27 thì R-DELIVERY = 168 | Bản R0 giữ nguyên, R1 và cầu nối −5 |
| RG-10 | Yêu cầu kênh lịch sử, chỉ có master hiện hành | Chưa đủ điều kiện thực hiện R-CHANNEL | Gap, ảnh hưởng và người quyết định |

Nếu chi phí của B chưa đến, có thể hiển thị riêng phạm vi A đã kiểm là 95 nếu chính sách công bố cho phép và nhãn phạm vi rõ ràng. Không hiển thị 173, 180 hoặc một total “đã hoàn chỉnh” bằng cách coi phần thiếu là 0.

Nếu nguồn cost dùng currency khác, dừng phép trừ trực tiếp. Cần quy tắc chuyển đổi, loại tỷ giá, ngày áp dụng, đơn vị và chính sách thiếu tỷ giá được xác nhận. Thêm annotation tiền tệ không tự thực hiện chuyển đổi và không tự chứng minh con số đã cùng currency role.

## 6. Xác minh nguyên mẫu mà không làm thay đổi hệ thống nguồn

Đây là nội dung học cách lựa chọn và nghiệm thu, không phải lệnh sửa hoặc triển khai trên tenant thật. Một lượt thử phải có phạm vi được phê duyệt, dữ liệu đại diện và đường truy cập được cấp. Không bỏ bảo vệ dữ liệu để lấy mẫu cho đủ.

Thứ tự kiểm chứng hữu ích:

1. **Chụp hợp đồng baseline:** lưu metadata đối tượng/phần tử, selection hữu hiệu, danh tính, cutoff, tập khóa, count và control theo công ty–kỳ–currency.
2. **Tách phép biến đổi mới:** ghi riêng công thức và nguồn bổ sung; không cho measure mới sửa tiền hoặc xóa dòng chuẩn.
3. **Kiểm quan hệ trước tính toán:** đếm đối tác theo từng khóa, giữ dòng không khớp và giải thích trường hợp nhiều đối tác; không chỉ so total cuối.
4. **So sánh ở cùng grain:** R-STD theo dòng nguồn và subtotal; R-DELIVERY theo công ty–kỳ–currency. Không yêu cầu hai đầu ra có cùng số hàng.
5. **Chạy các ca lỗi có chủ đích:** thiếu cặp net-zero, lặp cost, nạp thiếu, nhận lại, khác đồng tiền và thay đổi sau cutoff.
6. **Kiểm quyền trên từng đường:** tài khoản tổng hợp, tài khoản một công ty, không quyền, export và điều hướng nếu thuộc scope.
7. **Lưu khoảng chưa chứng minh:** tính năng chưa cấu hình, thiếu metadata hoặc chưa có đo hiệu năng phải để mở; không đổi thành PASS vì demo một số đúng.

Trong Custom CDS Views, tên của nguồn và association nên được gắn với bằng chứng chọn nguồn; field tính toán phải có mô tả dấu/đơn vị; filter không được lén đổi phạm vi để làm số khớp. Trong mô hình kho, lưu đường đi từ fact nguồn tới measure mới, phiên bản mapping và control nạp. Trong SAC, giữ nhãn measure, currency, scale và quy tắc tổng hợp nhất quán; một story đúng không thay thế kiểm tra nguồn dữ liệu phía dưới.

Các điều kiện về hiệu năng phải xuất phát từ nhu cầu, không gán một SLA chung cho mọi CDS. Phiếu thử nên ghi quy mô dữ liệu, số người dùng đại diện, selection, thời gian quan sát và ngưỡng được chấp nhận. Nếu chưa đo thì trạng thái là **chưa đo**, không ghi một thời gian dự kiến như kết quả thật.

## 7. Bàn giao và kiểm soát thay đổi sau khi chọn phương án

Một quyết định tốt có thể bị vô hiệu bởi release mới, successor, thay association, thêm currency hoặc thay role. Hồ sơ bàn giao cần chỉ ra sự kiện nào làm phải nghiệm thu lại.

| Thay đổi | Phần cần kiểm lại | Không được làm |
|---|---|---|
| CDS/phần tử chuyển trạng thái hoặc có successor | Phạm vi sử dụng, mapping, tập khóa, công thức và quyền | Đổi tên view rồi giữ toàn bộ PASS cũ |
| Thêm công ty hoặc năm | Khóa, phạm vi cost, currency và chính sách quyền | Mặc định cùng mã có cùng nghĩa ở mọi ngữ cảnh |
| Thêm trường text hoặc association | Multiplicity, ngôn ngữ, hiệu lực và tiền trước/sau join | Chỉ kiểm cột mới hiển thị đẹp |
| Thêm nguồn chi phí | Grain, đóng kỳ, currency, công thức và count | Append nguồn mới vào fact doanh thu cùng measure |
| Đổi đường nạp/connection | Loại nạp, cập nhật/xóa, nhận lại và đối soát | Giữ kết luận delta từ connection cũ |
| Đổi role hoặc consumer | Tổng, chi tiết, value help, export, điều hướng theo scope | Xem admin chạy được là quyền người dùng đã đúng |
| Dữ liệu đến muộn | Bản công bố, cầu nối chênh lệch và người chấp nhận | Ghi đè R0 rồi tuyên bố tái lập được R0 |

Gói bàn giao nên gồm phiếu quyết định, gap register còn mở, mapping nguồn–đích, tập chứng từ kiểm soát, kết quả thử có danh tính, cách nhận biết lượt nạp chưa đủ và đầu mối vận hành. Nếu phải transport hoặc publish nội dung tùy chỉnh, áp dụng quy trình của đúng công cụ/landscape và tổ chức; không dùng một thao tác Publish làm bằng chứng rằng toàn bộ các cổng dữ liệu/quyền đã đạt.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Viết custom CDS trước khi kiểm selection của chuẩn | Duy trì thêm object nhưng vẫn trả lời sai câu hỏi | Đo lại chuẩn với đúng date/status/ledger và người dùng trước |
| Chọn nguồn chỉ bằng tên hoặc prefix | Nhầm query, nguồn modeling hoặc extractor | Gắn danh tính, release/capability, consumer và dữ kiện thật vào phiếu nguồn |
| Coi Released là dùng được ở mọi công cụ | Không đúng visibility hoặc đường expose | Kiểm phạm vi key user/cloud development/API và field cần dùng |
| Thêm cost công ty–kỳ vào từng dòng REV | Trong case trừ 121 thay vì 27, kết quả 79 thay vì 173 | Aggregate về cùng company–period–currency, giữ cost một lần mỗi khóa |
| Dùng SUM DISTINCT theo số tiền để vá lặp | Xóa khoản hợp lệ khi hai khóa có cùng giá trị | Sửa grain, khóa và cardinality; đối chiếu số lần khớp từng nguồn |
| Dùng master hiện hành làm kênh lịch sử | Báo cáo quá khứ bị tái gán mà không thông báo | Tìm nguồn hiệu lực theo thời gian; nếu chưa có thì giữ gap hoặc đổi nhãn đầu ra được duyệt |
| Loại chứng từ đảo vì tổng không đổi | Mất hai khóa nhưng vẫn total 200 | Giữ quy tắc chọn posted và dấu; nghiệm thu tập khóa cùng subtotal |
| Coi quyền nguồn bảo vệ mọi bản sao | Báo cáo kho hoặc export lộ B cho U-A | Mô tả quyền đích riêng và chạy thử theo từng consumer/danh tính |
| Công bố khi thiếu cost với giá trị 0 | Số “đủ” sai hoặc không biết mức ảnh hưởng | Phân biệt ô thiếu với cost 0 có bằng chứng; chặn hoặc công bố phần rõ phạm vi |
| Đổi successor hoặc source rồi giữ PASS cũ | Vòng đời mới có thể đổi grain/trường/quyền | Lập bộ hồi quy và kết luận có phiên bản, giữ baseline đã chấp nhận |

## 9. Bài thực hành

### Bài 1. Phân loại khoảng thiếu trước khi mở rộng

Một báo cáo chuẩn được xác minh cho R-STD với tám khóa R0, A = 115/B = 85/tổng 200. Người dùng đưa ra bốn đề nghị: P1 thêm trường Company Code đã có nhưng chưa được chọn trong layout; P2 thêm kênh tại ngày chứng từ nhưng chỉ có kênh hiện hành; P3 chuyển dữ liệu sang kho trong khi mới biết query chuẩn chạy được; P4 thêm chi phí được duyệt A = 20/B = 7 từ nguồn company–period–currency.

Lập bảng bốn dòng gồm bản chất khoảng thiếu, hướng xử lý ban đầu, bằng chứng còn phải thu và người xác nhận. Không ghi tất cả là “custom CDS” hoặc tự coi khả năng query là khả năng extraction.

### Bài 2. Chọn grain và phát hiện phép trừ bị lặp

Tập doanh thu đã chuẩn hóa của kỳ K có ba dòng: A/R1=100, A/R2=−20, B/R3=50 triệu VND. Nguồn chi phí được duyệt có một dòng cho mỗi công ty–kỳ–VND: A=12 và B=8. Không có quy tắc phân bổ về invoice.

Tính bảng đúng theo công ty và total. Tính kết quả sai nếu join chi phí vào từng dòng rồi SUM(revenue−cost). Đề xuất grain đầu ra, khóa ghép và hai kiểm tra để tránh dùng một số tiền chi phí hai lần. Giải thích vì sao SUM DISTINCT theo cost không phải cách sửa tổng quát.

### Bài 3. Hai đối tượng ứng viên cùng có total 200

Baseline R0 là tám khóa trong case. Ứng viên S1 trả A = 115/B = 85/tổng 200 nhưng bỏ cả J002/J003. Ứng viên S2 giữ tám khóa và giá trị đúng, song trường `HistoricalChannel` mà yêu cầu cần chưa có bằng chứng về nguồn lịch sử hoặc phạm vi sử dụng. Metadata S2 chỉ xác nhận phần doanh thu hiện có cho đường đọc đã thử.

Lập quyết định riêng cho R-STD và R-CHANNEL đối với từng ứng viên. Nêu bốn bằng chứng cần trước khi chấp nhận sử dụng một phần tử bổ sung; không đồng nhất việc dùng được phần chuẩn với việc duyệt toàn bộ yêu cầu mới.

### Bài 4. Quyết định công bố khi hai nguồn đổi sau cutoff

R0 đã được chấp nhận: R-STD A = 115/B = 85/tổng 200; cost A = 20/B = 7; R-DELIVERY A = 95/B = 78/tổng 173. Sau cutoff có thêm credit memo A giảm 5 đã posted trong cùng kỳ; đồng thời `COST-CLOSE` được phê duyệt thêm cost B=2. Bản đích hiện đã nhận credit memo nhưng chưa nhận cost mới của B. Quyền U-A vẫn chỉ công ty A, U-0 không có scope.

Tính kết quả nguồn mới đầy đủ theo công ty và total; tính kết quả đích hiện tại; giải thích phần thiếu. Lập biên bản công bố có phiên bản, hai bằng chứng cần sau sửa và ba ca thử hồi quy có expected cụ thể. Không xóa R0 hoặc tự ghi nhận dữ liệu đích đã đồng bộ.

## 10. Câu hỏi tự kiểm tra

1. Khi nào sửa lựa chọn hoặc layout của báo cáo chuẩn phù hợp hơn tạo custom CDS?
2. Vì sao nhãn Released, supported capability và kết quả chạy được không thay thế nhau?
3. Vì sao chi phí company–period không thể tự coi là một thuộc tính cộng được trên từng dòng invoice?
4. Một query có total đúng có chứng minh extraction, delta và quyền ở kho đích đã đạt không? Cần tách những hợp đồng nào?
5. Khi chuyển sang successor, vì sao giữ total 200 chưa đủ để kết luận tương đương?

## 11. Đáp án gợi ý

<details>
<summary>Đối chiếu bốn bài thực hành</summary>

**Bài 1.** Một bảng xử lý ban đầu phù hợp:

| Đề nghị | Bản chất và hướng ban đầu | Bằng chứng cần thu | Người xác nhận |
|---|---|---|---|
| P1 | Thiếu hiển thị, chưa phải thiếu nguồn; thử layout/selection trên chuẩn | Field đã có, consumer hiển thị được, cùng tám khóa/115/85/200 và quyền | Chủ báo cáo cùng nhóm dữ liệu SAP |
| P2 | Thiếu dữ liệu lịch sử; chưa cam kết R-CHANNEL | Nguồn hiệu lực theo ngày, khóa join, độ phủ và ý nghĩa lịch sử | Chủ dữ liệu kênh và chủ chỉ tiêu |
| P3 | Một đường tích hợp mới, không phải chỉ sao query | Đối tượng/connection/type nạp được phép, grain/khóa, thử initial và quyền đích | Nhóm tích hợp, nhóm nguồn và đầu mối quyền |
| P4 | Measure mới kết hợp hai nguồn khác grain | Nguồn cost, đóng kỳ, currency, một cost mỗi company–period và công thức 95/78/173 | Chủ cost và chủ chỉ tiêu; nhóm mô hình kiểm kỹ thuật |

P1 có thể kết thúc mà không viết CDS mới. P2 không được vá bằng text hiện hành. P3 không được hứa delta từ bằng chứng query. P4 chọn lớp mô hình theo grain; cần kiểm khả năng công cụ thực tế, không mặc định mọi phép ghép phải thực hiện trong nguồn.

**Bài 2.** Bảng đúng:

| Công ty | Revenue | Cost | Kết quả đúng |
|---|---:|---:|---:|
| A | 100−20=80 | 12 | 68 |
| B | 50 | 8 | 42 |
| **Tổng** | **130** | **20** | **110** |

Join xuống dòng làm A trừ 12 hai lần: `100−12−20−12=56`; B là 42; total 98. Sai lệch −12 đúng bằng một lần cost A bị lặp. Grain đầu ra là công ty–kỳ–currency cùng role tiền tệ; xác minh duy nhất khóa đó bên cost và so cost sau join với 12/8/20. Kiểm tiếp số dòng/khóa fact và control 130 không đổi trước phần tính mới. DISTINCT trên cost không biết hai giá trị 12 thuộc hai khóa khác nhau, nên không bảo vệ được trường hợp nhiều ô hợp lệ cùng giá trị.

Hai kiểm tra có expected rõ ràng: **(1)** phía cost chỉ có một đối tác cho mỗi khóa công ty–kỳ–VND, với hai khóa A/K/VND và B/K/VND; **(2)** sau khi aggregate revenue rồi ghép cost, có hai ô đầu ra, cost A/B/tổng vẫn `12/8/20`, không thành `24/8/32`, và kết quả là `68/42/110`. Tập ba khóa revenue gốc vẫn phải truy lại được trong nguồn chi tiết; hai hàng đầu ra không có nghĩa được xóa một chứng từ.

**Bài 3.** Quyết định tách biệt:

| Ứng viên | R-STD | R-CHANNEL | Lý do |
|---|---|---|---|
| S1 | Chưa đạt hợp đồng truy vết: 6 thay vì 8 khóa | Chưa có cơ sở | Bỏ cặp +40/−40 không đổi total nhưng làm mất lịch sử |
| S2 | Có thể chấp nhận riêng phần chuẩn nếu đủ các cổng đã nêu trong scope | Chưa chấp nhận phần bổ sung | Chứng minh tám khóa/giá trị không tạo ra nguồn và quyền sử dụng kênh lịch sử |

Bốn nhóm bằng chứng cần trước khi dùng phần tử mới: (1) hệ thống/release và phạm vi phát hành phù hợp công cụ/consumer; (2) ý nghĩa và nguồn lịch sử với grain/khóa/hiệu lực; (3) kiểm số đối tác, ô thiếu và hồi quy giữ tám khóa/115/85/200; (4) kết quả truy cập theo danh tính cùng đường nạp/consumer nếu mở thêm. Người chịu trách nhiệm phải xác nhận các phần tương ứng, không dùng một chữ Released để đóng cả bốn nhóm.

**Bài 4.** Nguồn R1 đầy đủ có revenue A = 110/B = 85/tổng 195, cost A = 20/B = 9/tổng 29. R-DELIVERY đúng là A = 90/B = 76/tổng 166. Đích hiện có cost 20/7 nên A = 90/B = 78/tổng 168: B sai +2 và total sai +2. Revenue đích 195 đúng không chứng minh measure mới đầy đủ.

| Hạng mục biên bản | Nội dung đúng trong tình huống |
|---|---|
| Phiên bản | Giữ R0=200/27/173; đề nghị R1=195/29/166 với hai thay đổi nguồn đã nhận diện |
| Trạng thái hiện tại | Chưa nghiệm thu R1 toàn scope vì cost mới B chưa vào đích; không đổi nhãn 168 thành 166 |
| Phần có thể cân nhắc công bố | R-STD = 195 hoặc riêng A = 90 chỉ khi quy trình cho phép, có nhãn phạm vi và người chấp nhận; không tự quyết thay họ |
| Người xác nhận | Chủ revenue xác nhận credit memo; chủ cost xác nhận B +2; nhóm dữ liệu xác nhận nạp; đầu mối quyền xác nhận các đường đã thử |
| Bằng chứng sau sửa 1 | Manifest/control cost đầy đủ A = 20/B = 9/29, cùng mốc R1, không thiếu ô B |
| Bằng chứng sau sửa 2 | Tập 9 khóa revenue và subtotal 110/85/195, model 90/76/166, cầu nối R0→R1 rõ −5 revenue và +2 cost |

Ba ca hồi quy phải có expected:

| Ca | Đầu vào | Expected và bằng chứng |
|---|---|---|
| T-FULL | U-AB được phép cả hai công ty, dữ liệu R1 đủ | Revenue 110/85/195; cost 20/9/29; measure 90/76/166; số khóa nguồn đúng 9 |
| T-REPLAY | Giao lại cùng credit memo và cùng bản cost mới | Không thêm sự kiện; vẫn 9 khóa revenue và measure 166; log giao nhận khác current-state |
| T-RIGHTS | U-A và U-0 chạy các đầu ra trong scope | U-A chỉ 110 revenue/90 measure của A theo quyền được cấp, không lộ B = 76 hoặc total 166; U-0 không nhận dữ liệu/tổng của tập bảo vệ |

Không viết “đã PASS” cho các ca trên nếu mới là kế hoạch. Khi runtime còn chưa thử, biên bản phải giữ expected riêng với kết quả quan sát.

</details>

<details>
<summary>Đối chiếu năm câu hỏi tự kiểm tra</summary>

1. Khi trường/ngữ nghĩa đã có và hợp đồng không đổi, thử lựa chọn hoặc layout giúp tránh thêm object không cần thiết. Vẫn phải kiểm quyền và kết quả trên consumer thật.
2. Released nói về phạm vi sử dụng được công bố; capability giúp chọn mục đích phù hợp; chạy được là bằng chứng runtime của một trường hợp. Cả ba vẫn chưa tự chứng minh toàn bộ ngữ nghĩa, quyền hoặc khả năng vận hành.
3. Một cost của cả công ty–kỳ bị sao theo mỗi dòng invoice khi join. SUM sau đó nhân chi phí; muốn phân bổ về dòng phải có quy tắc khác được phê duyệt và tổng phân bổ được kiểm.
4. Không. Tách đọc/phân tích, extraction và mô hình/quyền đích; delta còn cần đối tượng, connection, loại nạp và hành vi cập nhật/nhận lại được xác minh. Số tổng đúng ở query chỉ thuộc scope đã thử của query.
5. Total 200 có thể còn đúng khi mất cặp đảo hoặc đổi phân bổ công ty. Cần so metadata/phần tử, tập khóa, count, subtotal, dấu/currency, selection, quyền và các trường hợp biên đã chấp nhận.

</details>

## 12. Checklist nghiệm thu lựa chọn CDS và yêu cầu mở rộng

- [ ] Đã ghi đúng đầu ra, tên chỉ tiêu và điều không nằm trong phạm vi, không gán tên lợi nhuận cho phép trừ chưa đầy đủ.
- [ ] Đã định danh hệ thống, edition, release, CDS và các phần tử thực sự cần dùng bằng bằng chứng được phép truy cập.
- [ ] Đã tách phạm vi phát hành, visibility, capability và consumer; phần chưa chứng minh không được đánh dấu đạt.
- [ ] Đã thử chuẩn với selection và quyền đúng trước khi kết luận phải tạo nội dung mới.
- [ ] Đã xác định grain, khóa đầy đủ, dấu, currency role, kỳ và cutoff cho từng nguồn và đầu ra.
- [ ] Đã kiểm số đối tác khớp từng khóa, dòng không khớp và tác động của association lên count/số tiền.
- [ ] Phép tính mới dùng cost/plan đúng grain; không SUM giá trị bị lặp và không vá bằng DISTINCT theo số tiền.
- [ ] Các gap lịch sử hoặc nguồn thiếu có trạng thái, ảnh hưởng và người xác nhận, không điền giả từ master hiện hành.
- [ ] Đã kiểm baseline bằng tập khóa, count, subtotal và total, gồm ca net-zero, thiếu dòng và nhận lại.
- [ ] Đã kiểm quyền đích, tổng/chi tiết/export/điều hướng trong scope; không lấy quyền admin hoặc nguồn làm bằng chứng thay thế.
- [ ] Đã phân biệt đề xuất, nguyên mẫu và kết quả nghiệm thu, lưu expected riêng với quan sát thực tế và giữ bản công bố cũ.
- [ ] Đã giao chủ sở hữu, vận hành, sự kiện phải hồi quy và các cổng release/transport/nạp còn mở trước khi tuyên bố hoàn tất.

## 13. Ghi nhớ

Dùng chuẩn không có nghĩa bỏ qua kiểm chứng; mở rộng không có nghĩa được đổi ngữ nghĩa chuẩn. Quyết định có kiểm soát chỉ rõ **đang thiếu gì, dữ liệu ấy có thật ở đâu, thay đổi ở lớp nào, ai được nhìn thấy và bằng chứng nào cho phép chấp nhận**. Trong mẫu, giữ tám khóa/200, tính mới 173 đúng grain và hoãn phần kênh lịch sử chưa đủ nguồn là ba quyết định riêng, không phải một lựa chọn “chuẩn hoặc custom” duy nhất.

## Tài liệu tham khảo

Các nguồn sau là tài liệu chính thức SAP để xác minh điều kiện sản phẩm được nhắc trong bài. Phải chọn tài liệu đúng release và môi trường thực tế; các fixture và mã ứng viên trong bài là dữ liệu học tập, không phải object hay khả năng đã kiểm trên tenant của người học.

1. [SAP — Creating Custom CDS Views](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/b0000072fe994d7b9d5e015adf066059.html?locale=en-US&state=PRODUCTION&version=2602.500): tra điều kiện nguồn và khuyến nghị modeling data source/association target khi tạo nội dung key user; liên kết chỉ rõ tài liệu 2602.
2. [SAP — Supported Capabilities for CDS Views](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0bebd08dffca45afa67b1f751199afd0/6a6ff32b25dd473080e6aeddbefecfca.html): tra supported capabilities và modeling pattern để chọn ngữ cảnh sử dụng, không coi chúng là kết quả nghiệm thu dữ liệu.
3. [SAP — Stability Contract for System-Internal Use (C1)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/b6fe6846e9c7488e8c7e6d4289918fe3.html): phân biệt phạm vi key user/cloud development và điều kiện developer extensibility của Public Edition.
4. [SAP — Providing Read Access to a Business Service That Consumes Released Objects](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6aa39f1ac05441e5a23f484f31e477e7/993c8fc86d3c4d8687688d74577fb6a5.html): tra quyền đọc cho business service tiêu thụ nguồn được bảo vệ trong phạm vi developer extensibility; không thay kiểm quyền ở kho hoặc SAC.
5. [SAP — Data Extraction](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/2f8f8f549ab4472b97b7f90a0ee28291.html): tra điều kiện nguồn và giới hạn full-load, không delta của kịch bản Data Extraction trong Custom CDS Views; không áp giới hạn này cho mọi CDS chuẩn.
6. [SAP — Lifecycle of a Released CDS View](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/a83833b222a34414998d74fff2e86a34.html?locale=en-US): tra Released/Deprecated, phần tử và successor để quản lý nội dung mới và nội dung hiện hữu.
7. [SAP — Side-by-Side Extensibility](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/2a17a3e1525f4f46a9c5156bd2d3bc87.html?locale=en-US): phân biệt extension tách khỏi lõi qua API/event được phát hành với một phép biến đổi dữ liệu trong mô hình phân tích.
