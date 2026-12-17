# Chọn truy vấn nguồn cho thẻ KPI cần công bố

> Một thẻ KPI hiển thị được số chưa chứng minh rằng truy vấn nguồn đã đúng. Trước khi đề nghị công bố, phải chứng minh số đó đúng phạm vi nghiệp vụ, đúng người xem, đúng cách tổng hợp và đi qua đường tiêu thụ mà loại thẻ thực sự hỗ trợ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Viết hợp đồng dữ liệu đủ rõ để chọn nguồn cho một thẻ KPI trong SAP Fiori.
- Phân biệt nguồn CDS, analytical query, dịch vụ tiêu thụ và cấu hình KPI; không chọn chỉ theo tên hoặc ảnh preview.
- Loại ứng viên sai grain, sai đơn vị, sai phân quyền hoặc không tương thích với loại nội dung cần công bố.
- Đối chiếu giá trị tổng, tập dòng đóng góp, tỷ lệ và kết quả theo từng người dùng.
- Bàn giao một quyết định chọn nguồn có bằng chứng và các điều kiện còn chặn công bố.

## 1. Bối cảnh và phạm vi

Trong phạm vi SAP Data Analytics, thẻ này là điểm tiêu thụ kết quả từ chứng từ SAP. Một mô hình đã dùng được cho trích xuất CDS, SAP Datasphere, BW/4HANA, SAP Business Data Cloud hoặc SAP Analytics Cloud không tự động trở thành nguồn hợp lệ cho mọi thẻ Fiori. Việc chọn nguồn phải quay về đúng hợp đồng của sản phẩm dữ liệu đang công bố.

Bài lấy **KPI số trong Manage KPIs and Reports của SAP S/4HANA Cloud Public Edition** làm đường tham chiếu. Khi dùng Private Edition hoặc on-premise, phải xác nhận lại ứng dụng, phiên bản, khả năng mở rộng và tài liệu tương ứng. Không sao chép đường dẫn dịch vụ hay quy trình của một môi trường sang môi trường khác.

Bài không thực hiện kích hoạt, cấp quyền, vận chuyển hay công bố trên tenant thật. Dữ liệu thực hành và tên ứng viên bên dưới hoàn toàn giả lập; chúng không phải đối tượng SAP được cung cấp sẵn. Chọn nguồn xong cũng chưa thay thế việc cấu hình ngưỡng, điều hướng, vận chuyển và nghiệm thu phát hành.

## 2. Bắt đầu bằng hợp đồng của con số

### 2.1. Một câu hỏi phải có một nghĩa kiểm chứng được

“Doanh thu tháng này” chưa phải yêu cầu đủ để chọn truy vấn. Nó có thể là giá trị đơn bán hàng, hóa đơn bán hàng, doanh thu đã ghi sổ, doanh thu thuần sau điều chỉnh hoặc doanh thu theo ngày cung cấp dịch vụ. Các số này có thể giống nhau ở một mẫu nhỏ nhưng khác nhau khi hủy, đảo, ghi bổ sung hoặc khác kỳ.

Hợp đồng tối thiểu phải trả lời:

| Thành phần | Câu hỏi phải chốt | Bằng chứng mong đợi |
|---|---|---|
| Nghĩa nghiệp vụ | Đếm hoặc cộng cái gì; loại trừ cái gì? | Quy tắc về loại chứng từ, trạng thái và tập tài khoản |
| Grain | Một dòng nguồn biểu diễn đối tượng nào? | Bộ khóa hoặc mô tả mức chi tiết thực tế |
| Phạm vi | Công ty, ledger, kỳ, phiên bản kế hoạch nào? | Bộ tham số và bộ lọc có giá trị cụ thể |
| Phép tổng hợp | SUM, distinct count, số dư thời điểm hay tỷ lệ? | Công thức tổng và ví dụ có nhiều nhóm |
| Đơn vị | Tiền tệ, đơn vị tính và hệ số hiển thị nào? | Trường đơn vị gắn với measure; quy tắc chuyển đổi |
| Thời điểm | Kỳ nghiệp vụ và độ mới dữ liệu được hiểu ra sao? | Dấu mốc kiểm tra, ngày nghiệp vụ và thời điểm chạy |
| Người xem | Người nào được thấy tập dữ liệu nào? | Ma trận người dùng thử và kết quả mong đợi |
| Đường tiêu thụ | Nội dung Fiori nào sẽ gọi nguồn bằng cách nào? | Cấu hình và kết quả thử đúng đường runtime |

**Grain** là mức chi tiết của một bản ghi. Ví dụ, “dòng tài khoản doanh thu của chứng từ kế toán theo ledger” khác “doanh thu theo công ty và tháng”. Không yêu cầu mọi KPI phải trả dữ liệu chi tiết chứng từ; cần biết nơi chứng minh tính đầy đủ của các dòng đóng góp trước khi chúng được tổng hợp thành số trên thẻ.

### 2.2. Mẫu hợp đồng trước khi tìm nguồn

```text
Tên nghiệp vụ: Doanh thu thuần đã ghi sổ trong tháng
Giá trị chính: tổng doanh thu theo dấu nghiệp vụ đã thống nhất
Lựa chọn: công ty được phép xem; một ledger; một kỳ đã chốt
Loại trừ: chứng từ chưa ghi sổ; dòng ngoài tập tài khoản doanh thu
Điều chỉnh: giữ tác động của dòng gốc, dòng đảo và dòng điều chỉnh trong kỳ
Đơn vị: một tiền tệ thống nhất; hệ số triệu chỉ áp dụng một lần
Mục tiêu: cùng công ty, kỳ, tiền tệ và một phiên bản kế hoạch
Tỷ lệ tổng: tổng thực hiện / tổng mục tiêu hợp lệ
Không có dữ liệu: phải phân biệt với kết quả bằng 0 và lỗi quyền truy cập
Độ mới: có tiêu chí kiểm tra và người phê duyệt; không gọi chung là thời gian thực
```

Tập tài khoản, ánh xạ dấu và cách xử lý đảo bút toán phải được xác nhận với chủ sở hữu nghiệp vụ của hệ thống thực tế. Mẫu trên không quy định kế toán chung cho mọi doanh nghiệp. Truy vấn khác hợp đồng thì không được chọn chỉ vì đang có sẵn.

## 3. Khóa đúng loại nội dung và đường tiêu thụ

### 3.1. Bốn lớp không được gộp làm một

| Lớp | Vai trò trong quyết định | Nhầm lẫn cần tránh |
|---|---|---|
| Nguồn nghiệp vụ | Chứa dữ kiện và quy tắc cần truy vết | Có tên “Revenue” là đúng doanh thu cần báo cáo |
| Mô hình hoặc truy vấn | Chọn trường, tham số và phép tổng hợp | Analytical query nào cũng dùng được ở mọi giao diện |
| Giao diện tiêu thụ | Cung cấp hợp đồng kỹ thuật cho ứng dụng gọi | Có preview nghĩa là dịch vụ runtime đã sẵn sàng |
| Cấu hình KPI | Gắn giá trị, lựa chọn và biểu diễn với người dùng | Thay nguồn mà không cần kiểm tra lại thẻ |

Trong tài liệu **Creating a KPI**, phần nguồn yêu cầu CDS view hoặc OData service, entity set và value measure; tham số đầu vào cũng cần giá trị runtime. Vì vậy phải ghi nhận đầy đủ liên kết này, không chỉ tên query. [SAP Help: Creating a KPI](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/fd638ce2b59c4a1bba87750183e658cf.html?locale=en-US&state=PRODUCTION&version=2608.500).

Entity set là tập thực thể được dịch vụ cung cấp; value measure là đại lượng được cấu hình làm giá trị KPI. Tên trường tương tự nhau không đủ: phải kiểm tra kiểu dữ liệu, ý nghĩa, đơn vị, tổng hợp và kết quả trả về của đúng cấu hình.

### 3.2. Có InA không thay cho bằng chứng phù hợp của KPI

SAP cũng có hướng dẫn thêm custom analytical query bằng **InA service** trong bối cảnh Review Booklet Designer. Đó là một đường tiêu thụ được mô tả riêng, không phải bằng chứng rằng một query chỉ có InA sẽ xuất hiện làm nguồn của mọi KPI số. [SAP Help: Adding Custom Queries Using an InA Service](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/c94b2ea05d11475f86dfc3aeeff6c28e.html?locale=en-US&state=PRODUCTION&version=2608.500), [SAP Help: Review Booklet Designer FAQs](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/028eec94750a40bc87ba34de7fece427.html).

Quy tắc lựa chọn ở đây là **chứng minh tương thích của đúng tổ hợp nguồn và loại nội dung**. Không kết luận InA kém hơn OData; cũng không kết luận OData thích hợp cho tất cả báo cáo. Nếu sản phẩm cần một review booklet hoặc story thay vì thẻ KPI số, phải sửa hợp đồng đầu ra trước khi đánh giá nguồn.

### 3.3. Đúng tài liệu nhưng sai phiên bản vẫn là rủi ro

Trước khi thử, ghi lại edition, release, ứng dụng và loại nội dung thực tế. Tránh trộn hướng dẫn SAP Smart Business đời cũ, SAP Smart Business service Neo và Manage KPIs and Reports hiện tại thành một chuỗi bước duy nhất.

Trong Manage KPIs and Reports, evaluation thể hiện một lựa chọn cụ thể của dữ liệu KPI cùng mục tiêu và ngưỡng. Do đó kiểm tra một query không gắn bộ lựa chọn sẽ thiếu một phần của nghĩa runtime. [SAP Help: Manage KPIs and Reports](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/c00cbf7fe8464663aee830fb6e7eec13.html?locale=en-US&state=PRODUCTION&version=2608.500).

## 4. Lập hồ sơ ứng viên và dùng điều kiện loại trừ

### 4.1. Hồ sơ nguồn có thể bàn giao

Với mỗi ứng viên, lập một bản ghi gồm:

1. **Định danh:** tên kỹ thuật được xác minh trong tenant; người sở hữu; mô tả nguồn; bản phát hành đang kiểm tra.
2. **Tình trạng sử dụng:** released hay chưa; đối tượng có bị deprecated; có hạn chế dùng cho mục đích dự kiến không.
3. **Khả năng tiêu thụ:** nguồn được chọn ở đâu; dịch vụ, entity set và measure nào thực sự dùng; trường hợp nào chưa có bằng chứng.
4. **Nghĩa dữ liệu:** tập chứng từ, trạng thái, grain, khóa, dấu, tiền tệ, ngày và kỳ.
5. **Tổng hợp:** các chiều làm thay đổi tổng; measure cộng được và measure không được SUM; quy tắc tỷ lệ tại dòng tổng.
6. **Tham số và bộ lọc:** bắt buộc, mặc định, người dùng được đổi, khả năng cố định trong evaluation và cách kiểm tra giá trị đã có hiệu lực.
7. **Quyền:** người gọi thực tế; tập dữ liệu được phép; quyền mở ứng dụng tách với giới hạn dữ liệu.
8. **Vận hành:** thời điểm kiểm tra, phạm vi và thời gian đáp ứng; cách biết dữ liệu mới đã được phản ánh; phụ thuộc kết nối nếu có.
9. **Đối chiếu:** giá trị kỳ vọng, nguồn kiểm chứng độc lập, chênh lệch đã giải thích, bằng chứng chưa đủ.

View Browser giúp khám phá CDS view và xem trạng thái release; phạm vi hiển thị của nó không giống Custom Analytical Queries. Việc tìm thấy một đối tượng chỉ là bước lập danh sách, chưa phải quyết định cho phép công bố. [SAP Help: View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html).

### 4.2. Không dùng điểm trung bình để che một lỗi chặn

Áp dụng các cổng bắt buộc trước khi so độ tiện dụng hoặc tốc độ:

| Cổng | Điều kiện đạt | Khi chưa đạt |
|---|---|---|
| G1. Đúng hợp đồng | Cùng nghĩa, grain và phạm vi của chỉ tiêu | Loại hoặc sửa mô hình rồi thử lại |
| G2. Đúng giao diện | Loại nội dung thực tế gọi được đúng nguồn | Chưa đủ điều kiện chọn cho thẻ này |
| G3. Đúng tổng hợp | Tổng, nhóm, đơn vị và tỷ lệ đều đúng | Không lấy giao diện để bù sai số |
| G4. Đúng quyền | Kết quả phù hợp từng người dùng, cả trường hợp không có quyền | Chặn công bố |
| G5. Đủ bằng chứng vận hành | Độ mới, hiệu năng và vòng đời phù hợp tiêu chí đã chốt | Ghi điều kiện còn mở, chưa tuyên bố sẵn sàng |

Một nguồn nhanh hơn nhưng lộ số của công ty khác không phải “ứng viên đứng thứ hai”. Nó trượt cổng bắt buộc.

```mermaid
flowchart TD
    A["Chốt hợp đồng KPI và người xem"] --> B["Khóa loại nội dung và phiên bản"]
    B --> C["Tìm ứng viên và kiểm tra vòng đời"]
    C --> D{"Đúng nghĩa và phạm vi?"}
    D -- Không --> X["Loại hoặc thiết kế lại"]
    D -- Có --> E{"Đúng giao diện runtime?"}
    E -- Chưa rõ --> Y["Giữ ở trạng thái chưa chứng minh"]
    E -- Có --> F["Kiểm tra tổng, grain và đơn vị"]
    F --> G["Kiểm tra từng người dùng"]
    G --> H["Đo độ mới và thời gian đáp ứng"]
    H --> I{"Đủ bằng chứng theo tiêu chí?"}
    I -- Chưa --> Y
    I -- Đủ --> J["Đề nghị chọn nguồn và bàn giao phát hành"]
```

## 5. Ví dụ hoàn chỉnh: chọn nguồn cho doanh thu và mức đạt kế hoạch

### 5.1. Hợp đồng giả lập đã chốt

Doanh nghiệp giả lập cần KPI doanh thu thuần đã ghi sổ tháng 11/2026. Kỳ 11 trùng tháng 11 theo lịch tài chính giả định của bài. Chỉ lấy một ledger đã chọn, chứng từ đã ghi sổ và các dòng thuộc tập tài khoản doanh thu đã duyệt. Công ty A và B là hai nhãn giả lập, không phải mã công ty tiêu chuẩn SAP.

- Giá trị thẻ chính: doanh thu thuần; thông tin bổ sung: kế hoạch và mức đạt kế hoạch.
- Tiền tệ chung: VND. Các bảng trình bày theo **triệu VND**, không phải dữ liệu nhiều tiền tệ chưa quy đổi.
- Doanh thu dương theo quy ước quản trị. Trong bộ mẫu này, dòng Có doanh thu có số kế toán âm, nên `doanh thu nghiệp vụ = - số tiền kế toán`.
- Giữ cả dòng gốc và dòng đảo khi chúng thuộc kỳ; cộng theo dấu. Không loại tất cả dòng mang quan hệ đảo một cách cơ học.
- Kế hoạch có một phiên bản được chọn, một dòng cho mỗi công ty và kỳ. Mục tiêu phải bị giới hạn theo cùng công ty mà người xem được phép thấy.
- Bộ kiểm thử ban đầu là ảnh dữ liệu cố định **S0**, gồm bảy dòng doanh thu dưới đây. Đây không phải giả định mọi truy vấn SAP đều hỗ trợ tham số đọc lại dữ liệu “as-of”.

Trong tenant thật, một chứng từ còn có các dòng cân đối khác. Bảng này chỉ là tập dòng tài khoản doanh thu sau lựa chọn nghiệp vụ, không phải sổ cái đầy đủ hay chứng từ kế toán cân bằng.

### 5.2. Dữ liệu đối chiếu độc lập S0

Khóa trong bài có dạng `(ledger, công ty, năm tài chính, chứng từ, dòng)`. Các nhãn A01–B03 bên dưới là phần chứng từ/dòng viết ngắn; tất cả cùng ledger và năm 2026. Mỗi dòng là một khóa khác nhau.

| Khóa rút gọn | Công ty | Diễn giải | Số tiền kế toán, triệu VND | Doanh thu nghiệp vụ, triệu VND |
|---|---|---|---:|---:|
| A01/1 | A | Ghi nhận gốc | -100 | 100 |
| A02/1 | A | Đảo dòng gốc A01/1 | 100 | -100 |
| A03/1 | A | Ghi nhận lại giá trị đúng | -90 | 90 |
| A04/1 | A | Điều chỉnh giảm riêng | 10 | -10 |
| B01/1 | B | Ghi nhận bán hàng thứ nhất | -60 | 60 |
| B02/1 | B | Ghi nhận bán hàng thứ hai | -40 | 40 |
| B03/1 | B | Điều chỉnh giảm | 5 | -5 |

Đối chiếu kế hoạch cùng phạm vi:

| Công ty | Kỳ | Phiên bản kế hoạch | Kế hoạch, triệu VND |
|---|---|---|---:|
| A | 11/2026 | Phiên bản đã chọn | 50 |
| B | 11/2026 | Phiên bản đã chọn | 200 |

Tính bằng dữ liệu nguồn trước khi xem thẻ:

```text
Thực hiện A = 100 - 100 + 90 - 10 = 80
Thực hiện B = 60 + 40 - 5 = 95
Thực hiện toàn phạm vi = 80 + 95 = 175 triệu VND
Tổng số tiền kế toán = -175 triệu VND
Kế hoạch toàn phạm vi = 50 + 200 = 250 triệu VND
Mức đạt toàn phạm vi = 175 / 250 × 100% = 70%
Số khóa doanh thu khác nhau = 7, gồm A: 4 và B: 3
```

Không cộng cả số tiền kế toán và doanh thu nghiệp vụ thành hai measure đồng nghĩa. Một đại lượng là dữ liệu dấu gốc; đại lượng kia là biến đổi theo hợp đồng hiển thị.

### 5.3. So sánh ba ứng viên

Các mô tả dưới đây là **giả thiết kiểm thử**, không phải kết quả đã chạy trên một tenant SAP thật.

| Ứng viên | Bằng chứng giả lập | Quyết định |
|---|---|---|
| A: nguồn tổng hợp toàn doanh nghiệp | Trả 175 nhưng không có bằng chứng giới hạn dữ liệu theo công ty của người gọi; người chỉ xem A vẫn nhận 175 | Loại ở G4; đúng tổng của quản trị viên không bù được sai quyền |
| B: analytical query dùng cho một nội dung khác | Đối chiếu nghiệp vụ đạt; chỉ chứng minh chạy được qua InA trong nội dung đó, chưa chứng minh giao diện của thẻ KPI đang chọn | Giữ là nguồn có khả năng tái sử dụng, chưa chọn cho thẻ này |
| C: nguồn có giao diện phù hợp thẻ dự kiến | Xác minh được lựa chọn nguồn, measure, bộ lọc; số và quyền đạt trên S0; vẫn cần đo trên tải đã thống nhất | Chọn có điều kiện cho bước xác minh vận hành, chưa đủ công bố |

Không chữa B bằng cách tự đặt một tên OData service vào hồ sơ. Nhóm phát triển phải xác nhận một thiết kế tiêu thụ được hỗ trợ, hoặc chủ sản phẩm thay đổi loại nội dung. Mọi thay đổi đều phải được thử lại từ cổng liên quan.

### 5.4. Vì sao đạt 175 vẫn có thể sai?

**Sai tập dòng nhưng không sai tổng.** Nếu bỏ cả A01/1 và A02/1, tổng vẫn bằng 175 vì chúng triệt tiêu nhau. Nguồn chỉ còn năm khóa và mất dấu vết dòng gốc/đảo. Với hợp đồng của bài, kiểm tra tổng đơn lẻ sẽ bỏ sót lỗi đầy đủ dữ liệu.

**Sai phân bổ nhưng không sai tổng.** Một nguồn trả A = 100, B = 75 vẫn cộng thành 175. Nó không phù hợp cho người chỉ được xem A, drill-down theo công ty hoặc kế hoạch theo công ty. Phải có đối chiếu ít nhất theo các chiều quyết định phạm vi và quyền.

**Đúng tổng trước join nhưng sai sau join.** Nếu mỗi dòng doanh thu nối được với hai dòng văn bản và cả hai đều tham gia tổng hợp, giá trị thành 350. Không dùng SUM trên số đã nhân bản rồi cho rằng công cụ hiển thị sẽ tự sửa. Giải pháp phải xử lý quan hệ và grain trước khi cung cấp số cuối.

**Đúng thực hiện nhưng sai mục tiêu.** Nối kế hoạch A = 50 với bốn dòng A và B = 200 với ba dòng B, rồi SUM kế hoạch sau join:

```text
Mục tiêu sai = 4 × 50 + 3 × 200 = 800
Tỷ lệ sai = 175 / 800 × 100% = 21,875%
Mục tiêu đúng = 50 + 200 = 250
Tỷ lệ đúng = 70%
```

Không dùng `SUM DISTINCT` để “sửa” mục tiêu một cách tổng quát: nếu hai công ty có cùng mục tiêu 50, phép loại trùng theo giá trị sẽ làm mất một mục tiêu hợp lệ. Cần giữ đúng khóa kế hoạch và quy tắc tổng hợp của nó.

**Đúng tỷ lệ chi tiết nhưng sai dòng tổng.** A đạt 160%, B đạt 47,5%. Trung bình số học là 103,75%, không phải 70%. Tỷ lệ tổng phải tính lại từ hai tổng hợp hợp lệ, không lấy trung bình các tỷ lệ công ty.

### 5.5. Sản phẩm bàn giao và ba quyết định thiết kế

Sản phẩm của ca này là **quyết định chọn nguồn có điều kiện và bộ tiêu chí kiểm chứng**, không phải một dịch vụ SAP đã được triển khai. Hợp đồng ở mục 5.1, hai bảng đầu vào ở mục 5.2 và bảng quyết định ứng viên ở mục 5.3 tạo thành một bộ hồ sơ; đầu ra kiểm chứng dưới đây hoàn tất đường đi từ chứng từ đến đề nghị chọn C.

| Quyết định thiết kế | Vì sao cần thiết | Cách thể hiện trong sản phẩm |
|---|---|---|
| Giữ đường truy vết khóa chứng từ, nhưng chỉ trả mức tổng cần cho thẻ | Cặp gốc/đảo có thể mất mà tổng không đổi; người xem KPI cũng không mặc nhiên được đọc chi tiết | Người kiểm chứng được phép đối chiếu bảy khóa; thẻ hiển thị tổng trong phạm vi của người gọi |
| Tổng hợp thực hiện và kế hoạch theo khóa tương thích trước khi tính tỷ lệ | Grain dòng chứng từ khác grain công ty/kỳ/phiên bản; join trực tiếp rồi SUM làm mục tiêu thành 800 | Mỗi khóa kế hoạch tính một lần; tổng 175/250 cho 70%, không lấy trung bình tỷ lệ công ty |
| Dùng các cổng bắt buộc thay vì điểm tổng hợp | Tốc độ hoặc tổng đúng không bù được lộ dữ liệu hay thiếu giao diện runtime | Loại A, chưa chọn B; C chỉ được đề nghị có điều kiện đến khi có bằng chứng G1–G5 trên tenant |

Các điều kiện dưới đây là **đầu ra kỳ vọng của bộ kiểm thử**, không phải quan sát đã thực thi:

| Mã | Given — đầu vào | When — thao tác | Then — điều kiện đạt |
|---|---|---|---|
| AC1 | S0; người U-AB được xem A+B; đúng ledger, kỳ và phiên bản kế hoạch | Chạy đúng giao diện thẻ dự kiến | Thực hiện 175 triệu VND, kế hoạch 250, mức đạt 70%; đường đối chiếu được phép chứng minh đủ bảy khóa |
| AC2 | S0; người U-A chỉ được xem A | Chạy với lựa chọn A, rồi thử đổi lựa chọn công ty theo đường ứng dụng hỗ trợ | Với A: thực hiện 80, kế hoạch 50, mức đạt 160%; khi đổi lựa chọn vẫn không nhận số hay chi tiết B ngoài quyền; không dữ liệu/từ chối là hợp lệ nếu yêu cầu chỉ B |
| AC3 | S0; người U-0 không có phạm vi được phép | Gọi cùng nội dung | Không tiết lộ dữ liệu bảo vệ; ghi nhận trạng thái không dữ liệu/từ chối theo thiết kế, không coi đó là doanh thu 0 |
| AC4 | Ca biên độc lập: thực hiện A vẫn 80, nhưng kế hoạch A bằng 0 hoặc bị thiếu | Tính mức đạt của A | Giữ đúng thực hiện; mức đạt không tính được và phân biệt nguyên nhân mục tiêu 0 với mục tiêu thiếu; không thay bằng 0% |

Đầu ra quyết định là **C — chọn có điều kiện, chưa công bố**. Bằng chứng giả lập giúp chọn hướng tiếp tục, không thay việc xác minh tên nguồn thật, quyền, vòng đời và số đo vận hành. Mẫu biên bản ở mục 9.2 là biểu mẫu hoàn chỉnh để bàn giao quyết định này; chỉ điền quan sát thực thi sau khi thực sự chạy.

## 6. Đọc kỹ measure, tham số và đơn vị trước khi chốt

### 6.1. Measure phải trả được câu trả lời ở mức tổng

Với từng measure, điền bảng kiểm nghĩa:

| Measure | Grain nghiệp vụ | Quy tắc tổng | Thử đối chứng |
|---|---|---|---|
| Doanh thu thuần | Các dòng doanh thu được lựa chọn | Cộng theo dấu, cùng tiền tệ và phạm vi | 80; 95; tổng 175 |
| Kế hoạch | Công ty, kỳ, phiên bản và tiền tệ | Mỗi khóa kế hoạch đúng một lần | 50; 200; tổng 250 |
| Mức đạt | Kết quả tính từ thực hiện và kế hoạch | Tính lại từ tổng thực hiện/tổng kế hoạch | 160%; 47,5%; tổng 70% |

Nguồn không cần trả đúng bảy hàng cho giao diện thẻ. Nó có thể trả hàng tổng hoặc hàng theo công ty. Tuy vậy, nhóm kiểm chứng cần một đường truy vết được phép dùng để chứng minh bảy khóa nguồn đã tham gia đúng. Không cấp dữ liệu chứng từ chi tiết cho mọi người chỉ để họ xem một con số.

Với đường cấu hình được tài liệu Creating a KPI mô tả, measure dùng cho mục tiêu/ngưỡng được chọn trong entity set hiện tại. Nếu chưa có mục tiêu phù hợp, phải thiết kế lại nguồn hoặc biểu diễn được hỗ trợ; không giả định thẻ tự nối được hai nguồn bất kỳ. [SAP Help: Creating a KPI](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/fd638ce2b59c4a1bba87750183e658cf.html?locale=en-US&state=PRODUCTION&version=2608.500).

### 6.2. Bộ lọc có hiệu lực phải được chứng minh

Phân biệt ba điều:

- **Tham số đầu vào** có thể quyết định cách nguồn được thực thi.
- **Bộ lọc nghiệp vụ** xác định phần dữ liệu người xem muốn phân tích.
- **Hạn chế quyền** giới hạn dữ liệu mà người xem được phép truy cập, kể cả khi đổi hoặc bỏ bộ lọc nghiệp vụ.

Đặt mặc định “công ty A” không thay thế kiểm soát quyền công ty A. Tương tự, ẩn trường công ty khỏi giao diện không chứng minh người dùng không thể nhận dữ liệu công ty B.

Bảng thử phải có giá trị cụ thể và xác nhận chúng đã có hiệu lực:

| Lựa chọn | Giá trị của S0 | Nếu bị bỏ quên |
|---|---|---|
| Ledger | Một ledger đã chốt | Có thể đếm cùng nghiệp vụ ở nhiều ledger |
| Năm/kỳ | 2026, kỳ 11 theo lịch đã nêu | Có thể lẫn chứng từ kỳ khác |
| Trạng thái | Đã ghi sổ | Có thể trộn nghiệp vụ chưa tạo tác động kế toán |
| Tập tài khoản | Chỉ các tài khoản doanh thu đã duyệt | Có thể cộng cả dòng đối ứng |
| Tiền tệ | Một loại VND thống nhất | Tổng nhiều tiền tệ mất nghĩa |
| Phiên bản kế hoạch | Một phiên bản được chọn | Mục tiêu có thể bị nhân hoặc trộn kịch bản |

### 6.3. Ba phép thử riêng cho định dạng

1. **Dấu:** nguồn kế toán -175 phải trở thành doanh thu nghiệp vụ +175 đúng một lần. Không đổi dấu tại cả query và lớp hiển thị.
2. **Scale:** nếu nguồn trả 175.000.000 VND, kết quả mong đợi theo triệu là 175. Nếu nguồn đã trả 175 theo đơn vị triệu VND, không chia thêm một triệu lần thành 0,000175.
3. **Tỷ lệ:** phải biết trường trả 0,70 hay 70 và cơ chế hiển thị phần trăm của nội dung đang dùng. Cả hai cách lưu có thể tồn tại trong thiết kế; chỉ một cấu hình nhất quán mới cho ra 70%. Không tự động nhân 100 thêm một lần.

Các ca biên phải được thống nhất: kế hoạch bằng 0, kế hoạch bị thiếu, doanh thu âm và doanh thu bằng 0. Ví dụ bài này quy định kế hoạch thiếu hoặc bằng 0 thì **không tính được mức đạt**, không hiển thị 0% như một kết quả bình thường. Doanh thu 0 với mục tiêu dương thì mức đạt bằng 0%. Quy tắc là của hợp đồng học tập, không phải mặc định chung của SAP.

## 7. Kiểm chứng quyền bằng đúng người gọi

### 7.1. Ma trận bắt buộc cho S0

| Người dùng giả lập | Phạm vi được phép | Thực hiện, triệu VND | Kế hoạch, triệu VND | Mức đạt |
|---|---|---:|---:|---:|
| U-A | Chỉ A | 80 | 50 | 160% |
| U-B | Chỉ B | 95 | 200 | 47,5% |
| U-AB | A và B | 175 | 250 | 70% |
| U-0 | Không có phạm vi doanh thu được phép | Không được tiết lộ số được bảo vệ | Không được tiết lộ số được bảo vệ | Không được tiết lộ số được bảo vệ |

U-0 có thể nhận trạng thái không dữ liệu hoặc bị từ chối theo thiết kế hợp lệ của ứng dụng. Tiêu chí an toàn là không lộ số, chi tiết hoặc thông tin nhạy cảm ngoài quyền; không bắt buộc mọi ứng dụng đều phải trả cùng một mã lỗi.

Một lỗi dễ bỏ sót: U-A nhận thực hiện 80 nhưng mục tiêu 250 của toàn doanh nghiệp. Khi đó mức đạt thành 32%, vừa sai hợp đồng vừa cho thấy nguồn mục tiêu không đi cùng phạm vi. Phải kiểm tra cả tử số, mẫu số, drill-down và các trợ giúp giá trị có liên quan.

### 7.2. Kiểm tra quyền ở đúng lớp, không chỉ ở tên query

Tài liệu SAP về CDS access controls lưu ý cơ chế quyền của analytical query phụ thuộc mô hình bên dưới; quyền ở cube và dimension cũng cần xem xét riêng. Với analytical projection view, tài liệu ngôn ngữ ABAP quy định áp dụng access control của thực thể được chiếu, không khai báo DCL riêng trên query đó. Không suy rằng thêm một annotation vào query là đủ bảo vệ dữ liệu. [SAP Help: CDS Access Controls](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361386606.html), [SAP ABAP: Analytical Projection View](https://help.sap.com/docs/abap-cloud/abap-keyword/cds-ddl-define-transient-view-entity-as-projection-on-analytical-query?locale=en-US&state=PRODUCTION&version=latest).

Trong thực hành chọn nguồn, hãy yêu cầu nhóm phụ trách xác minh cơ chế phù hợp đúng loại đối tượng. Bằng chứng quyết định vẫn là chạy đúng đường tiêu thụ bằng người dùng thử đại diện, với quyền dự kiến trên môi trường kiểm thử. Không lấy preview bằng tài khoản quyền rộng làm bằng chứng cho người dùng nghiệp vụ.

Không tắt kiểm tra quyền để làm cho thẻ “hiện đủ số”. Khi số ít hơn dự kiến, kiểm tra song song phạm vi nghiệp vụ và phạm vi được phép; số ít hơn chưa chắc là mất dữ liệu nguồn.

## 8. Độ mới, hiệu năng và vòng đời của nguồn

### 8.1. Tách kỳ nghiệp vụ khỏi thời điểm dữ liệu nhìn thấy

Ngày ghi sổ quyết định dòng thuộc kỳ nào theo hợp đồng. Thời điểm dòng đã được nguồn tiêu thụ phản ánh quyết định nó xuất hiện trong lần chạy nào. Hai điều này không đồng nhất.

Giả sử sau khi lưu bộ S0, xuất hiện thêm một dòng đã ghi sổ thuộc tháng 11: A05/1, doanh thu nghiệp vụ **-5 triệu VND**. Bộ dữ liệu sau thay đổi gọi là **S1**:

```text
S1: A = 75; B = 95; tổng thực hiện = 170
Số khóa = 8; kế hoạch vẫn = 250
Mức đạt toàn phạm vi = 170 / 250 × 100% = 68%
```

Đây là một ca thay đổi riêng, không cộng chung với các ca lỗi ở mục 5.4. Với dữ liệu động, không so ảnh thẻ S0 với báo cáo nguồn S1 rồi kết luận query sai mà chưa căn lại dấu mốc.

Nếu nguồn không hỗ trợ đọc lại ảnh dữ liệu lịch sử, hãy lưu bằng chứng của cùng đợt thử hoặc dùng bộ dữ liệu kiểm thử kiểm soát được. Không đặt thêm tham số “as-of” tưởng tượng vào mô hình chỉ để mô tả quy trình đối chiếu.

### 8.2. Đo trên đường người dùng sẽ sử dụng

Tiêu chí vận hành do chủ sản phẩm thống nhất trước. Một mẫu ghi kết quả, chưa có số đo thực tế:

| Nội dung | Phải ghi nhận |
|---|---|
| Phạm vi tải | Số công ty, khoảng kỳ và kích thước dữ liệu của ca đo |
| Danh tính | Người gọi và vai trò thực tế, không chỉ tài khoản quản trị |
| Đường chạy | Ứng dụng, nội dung và nguồn được chọn |
| Thời gian | Số lần thử; lần đầu và lần lặp; kết quả so với tiêu chí đã chốt |
| Độ mới | Khi nào A05/1 sẵn sàng tại nguồn và khi nào runtime phản ánh S1 |
| Lỗi | Hiện tượng quan sát; giá trị có bị giữ lại từ lần trước không |

Nếu lần tải S1 thất bại nhưng màn hình còn 175 từ S0, không dùng 175 làm bằng chứng “dữ liệu vẫn đúng”. Trạng thái thất bại và dấu mốc dữ liệu phải được ghi rõ. Không đặt một SLA phổ quát cho mọi hệ thống SAP từ ví dụ học tập.

### 8.3. Nguồn còn dùng được hôm nay chưa chắc hợp lý cho lần phát hành tới

Kiểm tra vòng đời riêng cho nguồn và cho nội dung được cung cấp sẵn. Ví dụ, thông báo Public Edition 2608 về Sales Order Fulfillment Analysis mô tả nguồn OData bị deprecated có successor, trong khi nhóm/KPI/report sử dụng nó bị deprecated không có successor tương ứng. Không suy từ đó rằng mọi OData bị loại bỏ hoặc thay nguồn sẽ tự di chuyển toàn bộ nội dung. [SAP Help: Deprecation of OData-Based Data Source for Sales Order Fulfillment Analysis](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/fd6a72f312a74b6a935d1a2ea741dd26.html?locale=en-US&version=2608.00).

Hồ sơ đề nghị chọn nguồn phải ghi rủi ro thay thế, chủ sở hữu và thời điểm xác minh vòng đời. Không công bố dựa chỉ trên việc dịch vụ chưa ngừng hoạt động.

## 9. Đóng gói bằng chứng để đề nghị chọn nguồn

### 9.1. Gói kiểm chứng tối thiểu

Bàn giao một bộ thông tin người khác có thể tái lập mà không cần đoán:

- Hợp đồng chỉ tiêu cùng phiên bản; bộ dữ liệu hoặc dấu mốc đối chiếu.
- Định danh nguồn đã xác minh, đúng ứng dụng/edition/release và liên kết tài liệu liên quan.
- Measure chính, đơn vị, phép tổng hợp, bộ tham số và bộ lọc có hiệu lực.
- Kết quả theo nhóm nghiệp vụ và người dùng; số kỳ vọng, số quan sát, chênh lệch và kết luận.
- Bằng chứng tập khóa hoặc kiểm soát đầy đủ ở đường đối chiếu được phép; không kèm dữ liệu nhạy cảm ngoài phạm vi người nhận.
- Kết quả ca thay đổi S1, ca lỗi tải và ca biên nếu thuộc phạm vi nghiệm thu.
- Kết quả hiệu năng/độ mới so với tiêu chí; những kiểm tra chưa thực hiện.
- Quyết định chọn/loại, người chịu trách nhiệm và các điều kiện còn chặn bước công bố.

Không dùng cùng một query, cùng một phép join và cùng một lỗi làm cả bên tính KPI lẫn bên “đối chiếu độc lập”. Với ca mẫu, bảng bảy khóa và bảng kế hoạch là cơ sở tính tay riêng; trong thực tế cần đường đối chiếu nghiệp vụ đã được phê duyệt.

### 9.2. Mẫu biên bản không giả mạo kết quả runtime

```text
Trạng thái đề nghị: CHỌN CÓ ĐIỀU KIỆN, CHƯA CÔNG BỐ
Ứng viên: C (nhãn giả lập, phải thay bằng định danh đã xác minh)
Hợp đồng: doanh thu đã ghi sổ tháng 11/2026, một ledger, VND
S0 kỳ vọng: A 80; B 95; tổng 175; mục tiêu 250; mức đạt 70%
Kiểm soát đầy đủ: 7 khóa doanh thu, trong đó A 4 và B 3
Quyền kỳ vọng: U-A 80/50; U-B 95/200; U-AB 175/250; U-0 không lộ số
S1 kỳ vọng: A 75; B 95; tổng 170; mục tiêu 250; mức đạt 68%; 8 khóa
Bằng chứng thực thi: chưa chạy trên tenant thật trong bài học
Điều kiện còn mở: xác minh cấu hình thật, chạy ma trận quyền,
                  đo độ mới/hiệu năng và hoàn tất quy trình phát hành
```

Biên bản trong bài là **kế hoạch và kết quả tính kỳ vọng**, không phải chứng nhận C đã đạt các điều kiện trên tenant. Khi chạy thực tế, bổ sung riêng cột “quan sát”, thời điểm, người chạy và bằng chứng. Chỉ chuyển sang đề nghị công bố sau khi các cổng bắt buộc đều đạt.

### 9.3. Khi nào phải mở lại quyết định chọn nguồn?

Mở lại kiểm tra khi đổi nguồn/measure, đơn vị, grain, khóa join, lịch tài chính, ledger, phiên bản kế hoạch, cơ chế quyền hoặc đường tiêu thụ. Thay đổi phạm vi công ty cũng có thể làm một nguồn từng đạt trở thành không còn phù hợp. Giữ bằng chứng bản trước để giải thích vì sao số thay đổi; không ghi đè số kỳ vọng S0 bằng S1 mà bỏ mất dấu mốc.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả có thể quan sát | Cách xử lý đúng |
|---|---|---|
| Chọn query vì tiêu đề gần giống KPI | Giá trị đơn hàng bị gọi là doanh thu đã ghi sổ | Đối chiếu loại chứng từ, trạng thái và thời điểm tạo số |
| Lấy preview quyền rộng làm nghiệm thu | Người nghiệp vụ thấy tổng ngoài phạm vi | Chạy ma trận bằng người dùng đại diện: U-A phải thấy 80/50, không phải 175/250 của U-AB trên S0 |
| Coi InA và OData là hai tên cho cùng một bằng chứng | Nguồn không chọn được ở loại thẻ dự kiến | Xác minh đúng đường tiêu thụ hoặc đổi thiết kế có kiểm soát |
| Cộng measure không cộng được | Tổng tỷ lệ hoặc số dư thời điểm sai | Tính tỷ lệ từ tổng tử số/mẫu số; chọn số dư theo thời điểm chốt thay vì cộng số dư qua các ngày |
| Cộng nhiều tiền tệ rồi gắn nhãn VND | Một số nhìn hợp lệ nhưng vô nghĩa | Giới hạn tiền tệ hoặc dùng chuyển đổi đã được xác minh |
| Nối kế hoạch vào từng dòng thực hiện rồi SUM | Mẫu số phình từ 250 lên 800 | Tổng hợp theo khóa công ty/kỳ/phiên bản/tiền tệ tương thích; mỗi khóa kế hoạch tính một lần |
| Chỉ so tổng 175 | Bỏ sót cặp gốc/đảo hoặc phân bổ sai | Đối chiếu bảy khóa và phân bổ A 80, B 95 trên S0 tại đường kiểm chứng được phép |
| Dùng bộ lọc thay cho kiểm soát quyền | Có thể bỏ lọc để đọc dữ liệu khác | Kiểm thử hạn chế dữ liệu độc lập với bộ lọc |
| Chọn nguồn có tên nhưng chưa kiểm tra vòng đời | Nội dung khó duy trì ở release tiếp theo | Ghi tình trạng và phương án thay thế có chủ sở hữu |
| Gọi dữ liệu “real-time” vì màn hình tự tải | Không biết số đang thuộc ảnh dữ liệu nào | Đo độ mới, giữ thời điểm và trạng thái lỗi |
| Sửa dấu/scale ở nhiều lớp | Số bị đảo lại hoặc chia triệu hai lần | Chỉ định rõ lớp chịu trách nhiệm biến đổi |
| Ghi “đã công bố” sau khi thử query | Người nhận tưởng thẻ và quyền đã sẵn sàng | Phân biệt chọn nguồn, cấu hình, kiểm thử và phát hành |

## Bài thực hành

Các bài tập dưới đây độc lập với nhau. Chỉ dùng dữ kiện của từng bài; không cộng các sai lệch hoặc thay đổi của bài khác. Hãy làm trước khi mở phần tự đối chiếu.

### Bài tập 1. Chọn nguồn theo cổng bắt buộc

Một KPI số phải dùng hợp đồng doanh thu đã ghi sổ và chỉ hiển thị công ty mà người gọi được phép thấy. Có ba ứng viên:

- N1 có số liệu, quyền và bằng chứng giao diện phù hợp; chưa có phép đo độ mới theo tiêu chí đã duyệt.
- N2 nhanh nhất, giao diện phù hợp; U-A vẫn thấy 175 của A+B thay vì 80 của A.
- N3 có cùng nghĩa nghiệp vụ; mới chứng minh được trong một nội dung InA khác, chưa có bằng chứng tương thích loại thẻ này.

Yêu cầu: phân loại từng ứng viên, chọn ứng viên để tiếp tục xác minh và nêu chính xác điều còn chặn công bố. Không tự cho rằng phép đo chưa thực hiện đã đạt.

### Bài tập 2. Đúng tổng chưa đủ

Bộ chuẩn độc lập gồm bảy khóa dưới đây, cùng kỳ, ledger và tiền tệ. Cột số là doanh thu nghiệp vụ theo triệu VND; A có bốn khóa và B có ba khóa.

| Khóa | Công ty | Doanh thu |
|---|---|---:|
| A01/1 | A | 100 |
| A02/1 | A | -100 |
| A03/1 | A | 90 |
| A04/1 | A | -10 |
| B01/1 | B | 60 |
| B02/1 | B | 40 |
| B03/1 | B | -5 |

Nguồn thử Q chỉ trả A03/1, A04/1 và ba khóa B với giá trị đúng như bảng. Nguồn thử R trả A = 100 và B = 75. Tập khóa chuẩn là đầy đủ theo hợp đồng của bài tập.

Yêu cầu:

1. Tính tổng của Q và số khóa còn lại; nêu hai khóa thiếu.
2. Tính chênh lệch theo công ty của R so với chuẩn, dù tổng bằng nhau.
3. Đề xuất hai phép đối chiếu bổ sung ngoài tổng toàn phạm vi.

### Bài tập 3. Mục tiêu và tỷ lệ

Thực hiện của A = 80, B = 95; mục tiêu của A = 50, B = 200, cùng triệu VND. Bảng thực hiện chi tiết có bốn dòng A và ba dòng B. Một thiết kế nối mục tiêu vào từng dòng rồi SUM mục tiêu. Thiết kế khác lấy trung bình tỷ lệ A và B. U-A chỉ được xem A; cả thực hiện và mục tiêu phải theo cùng phạm vi quyền. Hợp đồng quy định mục tiêu thiếu/bằng 0 thì mức đạt không tính được, không hiển thị như 0% hợp lệ. Không có thay đổi dữ liệu trong bài này.

Yêu cầu: tính tỷ lệ đúng toàn phạm vi, tỷ lệ sai của hai thiết kế, và tỷ lệ mà U-A phải thấy khi chỉ được xem A. Nêu cách xử lý mục tiêu thiếu theo hợp đồng bài học.

### Bài tập 4. Thiết kế nghiệm thu khi dữ liệu thay đổi và tải lỗi

Ảnh S0 có bảy khóa: A đạt 80, B đạt 95; kế hoạch A = 50, B = 200; tất cả theo triệu VND, cùng kỳ 11/2026 và ledger. U-A chỉ được xem A; U-AB được xem A+B. Có thêm đúng một khóa A05/1 đã ghi sổ trong kỳ, doanh thu -5; ảnh mới gọi là S1, kế hoạch không thay đổi. Lần tải mới thất bại, màn hình vẫn giữ số 175 của S0; chưa có bằng chứng lần gọi thành công trên S1. Ca biên kế hoạch A bằng 0 là **ca thử riêng**, không ghi đè kế hoạch của S1; theo hợp đồng, mức đạt khi mẫu số bằng 0 là không tính được.

Yêu cầu:

1. Tính kỳ vọng S1 gồm tổng, số khóa, kết quả theo công ty và mức đạt.
2. Viết bốn tiêu chí Given–When–Then cho lần tải S1 thành công của U-AB, giới hạn U-A, ca kế hoạch A bằng 0 và lần tải mới thất bại. Nêu rõ đầu ra cần bảo vệ, không tự giả định đã chạy đạt.
3. Quyết định có được đánh dấu kiểm tra độ mới đạt hay không; viết hai câu bàn giao phân biệt kỳ vọng tính toán và kết quả thực thi.

## Câu hỏi tự kiểm tra

1. Vì sao một analytical query chạy được trong công cụ khác chưa đủ để chọn làm nguồn cho thẻ KPI này?
2. Vì sao không được dùng mặc định công ty A làm bằng chứng bảo vệ quyền công ty A?
3. Vì sao dùng `SUM DISTINCT` theo giá trị mục tiêu không sửa được vấn đề grain một cách tổng quát?
4. Vì sao 70% là tỷ lệ tổng đúng nhưng 103,75% không đúng? Khi nào phải tách không có mục tiêu khỏi doanh thu bằng 0?
5. Một nguồn có successor thì các KPI có sẵn sử dụng nó có chắc được thay thế tương ứng không? Hồ sơ cần ghi gì trước khi đề nghị công bố?

## Đáp án gợi ý

### Đối chiếu bài tập

<details>
<summary>Mở kết quả và lập luận cho bốn bài tập</summary>

**Bài tập 1**

- N1 là ứng viên nên tiếp tục: đã có bằng chứng các cổng về nghĩa, giao diện và quyền theo đề, nhưng chưa hoàn tất bằng chứng vận hành. Chọn có điều kiện, không gọi là sẵn sàng công bố.
- N2 trượt quyền: U-A nhận 175 thay vì 80, chênh 95 triệu VND thuộc B. Không xếp hạng cao hơn nhờ tốc độ.
- N3 chưa chứng minh giao diện tương thích của thẻ được yêu cầu. Kết quả ở một nội dung khác không lấp được khoảng trống đó.
- Điều còn chặn N1 là phép kiểm tra độ mới theo tiêu chí đã duyệt, cùng bằng chứng thực thi tương ứng. Không bịa thời gian hoặc kết luận đạt trước khi đo.

**Bài tập 2**

1. Q còn năm khóa. Hai khóa thiếu là A01/1 và A02/1; phần đóng góp mất đi bằng 100 - 100 = 0. Q vẫn có A = 90 - 10 = 80, B = 95 và tổng 175.
2. R có chênh lệch A = 100 - 80 = +20; B = 75 - 95 = -20 triệu VND. Tổng chênh lệch bằng 0 không làm phân bổ trở nên đúng.
3. Đối chiếu tập khóa đóng góp với bộ chuẩn phát hiện Q thiếu hai khóa; đối chiếu số theo công ty phát hiện R sai phân bổ. Hai phép kiểm tra bổ sung cho nhau, không thay thế nhau.

**Bài tập 3**

- Tỷ lệ tổng đúng: (80 + 95) / (50 + 200) × 100% = 70%.
- SUM mục tiêu sau join: 4 × 50 + 3 × 200 = 800; tỷ lệ sai = 175 / 800 × 100% = 21,875%.
- Tỷ lệ A = 80/50 = 160%; B = 95/200 = 47,5%; trung bình sai = (160% + 47,5%)/2 = 103,75%.
- U-A phải thấy 80, mục tiêu 50 và mức đạt 160%. Nếu mẫu số vẫn là 250 thì kết quả 32% không đạt hợp đồng.
- Mục tiêu thiếu hoặc bằng 0: không tính được mức đạt theo quy định bài này. Không đổi thành 0% để che sự thiếu dữ liệu. Với mục tiêu dương và thực hiện bằng 0, mức đạt mới thật sự là 0%.

**Bài tập 4**

- S1 có tám khóa; A = 75, B = 95, tổng = 170 triệu VND; kế hoạch 250; mức đạt toàn phạm vi 68%. U-A có mức đạt 75/50 = 150%; B vẫn đạt 95/200 = 47,5%.
- Bộ tiêu chí nghiệm thu gợi ý:

| Given | When | Then |
|---|---|---|
| S1; U-AB; kế hoạch A 50 và B 200 | Lần tải đúng runtime thành công | Trả tổng 170, mục tiêu 250, mức đạt 68%; đối chiếu được tám khóa trong đường kiểm chứng được phép |
| S1; U-A chỉ được xem A | Chạy với lựa chọn A, rồi thử đổi lựa chọn công ty theo chức năng được hỗ trợ | Với A: trả 75, mục tiêu 50, mức đạt 150%; không lộ B, kể cả mẫu số kế hoạch; yêu cầu chỉ B có thể không dữ liệu/bị từ chối |
| Ca độc lập: A thực hiện 75, kế hoạch bằng 0 | Tính mức đạt A | Không chia cho 0; báo mức đạt không tính được, không đổi thành 0% hay ảnh hưởng số thực hiện 75 |
| Đã có S0 175; lần tải S1 mới thất bại | Xem trạng thái sau lỗi | Không ghi 175 là kết quả mới; lưu lỗi và dấu mốc cũ, không đánh dấu đạt độ mới |

Các tiêu chí tách tính đúng số, giới hạn dữ liệu, ngoại lệ mẫu số và trạng thái lỗi; một tiêu chí đạt không thay ba tiêu chí còn lại.

- Kiểm tra độ mới chưa đạt: lần tải thất bại, chưa có kết quả runtime thành công phản ánh S1. Số 175 còn trên màn hình thuộc bằng chứng cũ, không phải bằng chứng nguồn mới đúng.
- Mẫu hai câu bàn giao: “Theo bộ S1, kỳ vọng thực hiện 170 triệu VND và mức đạt 68%, với tám khóa doanh thu. Lần tải mới thất bại và giao diện còn số S0, nên chưa xác nhận độ mới hay hoàn tất nghiệm thu nguồn.”

</details>

### Đối chiếu câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án năm câu tự kiểm tra</summary>

1. Cần khớp loại nội dung, giao diện tiêu thụ, phiên bản và cấu hình runtime. Đúng nghĩa nghiệp vụ là một cổng, không thay thế cổng tương thích kỹ thuật.
2. Mặc định là lựa chọn ban đầu và có thể không phải hạn chế truy cập. Phải thử người dùng thật với phạm vi được phép, kể cả đổi/bỏ lọc và đường điều hướng được hỗ trợ, để không lộ dữ liệu ngoài quyền.
3. Hai công ty có mục tiêu cùng bằng 50 vẫn là hai khóa kế hoạch hợp lệ, tổng phải là 100. `SUM DISTINCT` theo giá trị chỉ giữ 50, nên làm mất một mục tiêu hợp lệ. Phải tổng hợp theo khóa nghiệp vụ của kế hoạch, không khử trùng theo số tiền.
4. Tỷ lệ tổng lấy 175/250; 103,75% là trung bình các tỷ lệ có mẫu số khác nhau. Khi mục tiêu thiếu/bằng 0 thì tỷ lệ không tính được theo hợp đồng; thực hiện 0 với mục tiêu dương thì tỷ lệ là 0% hợp lệ.
5. Không. Vòng đời của nguồn và của nội dung sử dụng nguồn cần xác minh riêng. Ghi đối tượng/release đang dùng, thông báo thay đổi liên quan, cách thay thế được xác nhận, người sở hữu và bằng chứng kiểm tra lại trước phát hành.

</details>

## Checklist nghiệm thu

- [ ] Tên KPI được chuyển thành hợp đồng có tập chứng từ, grain, thời gian và quy tắc nghiệp vụ cụ thể.
- [ ] Edition, release, ứng dụng và loại nội dung được ghi rõ; không ghép hướng dẫn từ các sản phẩm khác nhau.
- [ ] Định danh nguồn, tình trạng sử dụng và đường tiêu thụ được xác minh, không tự đặt tên kỹ thuật.
- [ ] Measure chính có đúng nghĩa, dấu, tiền tệ và hệ số hiển thị; tỷ lệ không nhân phần trăm hai lần.
- [ ] Tham số và bộ lọc có giá trị thực tế, với bằng chứng đã có hiệu lực.
- [ ] Tổng, phân bổ theo chiều trọng yếu và tập đóng góp được đối chiếu độc lập.
- [ ] Mục tiêu đúng grain, đúng phiên bản, cùng phạm vi với thực hiện và không bị nhân sau join.
- [ ] Dòng tổng của tỷ lệ được tính từ các tổng hợp hợp lệ, không cộng/trung bình máy móc tỷ lệ con.
- [ ] Ma trận quyền bao gồm người chỉ xem một công ty, người xem toàn phạm vi và người không được xem; không dùng tài khoản quyền rộng thay tất cả.
- [ ] Ca thiếu dữ liệu, mục tiêu bằng 0, dữ liệu điều chỉnh và lỗi tải có cách diễn giải được thống nhất.
- [ ] Hiệu năng và độ mới được đo theo tiêu chí đã duyệt; nguồn và nội dung được kiểm tra vòng đời riêng.
- [ ] Biên bản phân biệt rõ kỳ vọng, quan sát thực thi, điều kiện còn mở và bước phát hành chưa thực hiện.

## Ghi nhớ

Chọn nguồn cho thẻ KPI là chọn một hợp đồng có thể chứng minh. Đúng số tổng, đúng giao diện, đúng quyền và đủ bằng chứng vận hành phải cùng đạt; không yếu tố nào tự bù được yếu tố còn thiếu.

## Tài liệu tham khảo

Tra đúng edition và release đang triển khai trước khi áp dụng các chi tiết cấu hình:

1. [Creating a KPI, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/fd638ce2b59c4a1bba87750183e658cf.html?locale=en-US&state=PRODUCTION&version=2608.500): các trường cấu hình nguồn và mục tiêu.
2. [Manage KPIs and Reports](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/c00cbf7fe8464663aee830fb6e7eec13.html?locale=en-US&state=PRODUCTION&version=2608.500): loại nội dung và vai trò của evaluation.
3. [View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html): khám phá CDS và xem thông tin trạng thái.
4. [Adding Custom Queries Using an InA Service](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/c94b2ea05d11475f86dfc3aeeff6c28e.html?locale=en-US&state=PRODUCTION&version=2608.500): đường bổ sung query bằng InA trong bối cảnh riêng của tài liệu.
5. [CDS Access Controls](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361386606.html): các lưu ý về kiểm soát dữ liệu của mô hình analytical CDS.
6. [ABAP CDS Analytical Projection View](https://help.sap.com/docs/abap-cloud/abap-keyword/cds-ddl-define-transient-view-entity-as-projection-on-analytical-query?locale=en-US&state=PRODUCTION&version=latest): quy tắc của loại query này, không áp dụng máy móc cho mọi kiểu CDS.
7. [Deprecation of OData-Based Data Source for Sales Order Fulfillment Analysis, Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/fd6a72f312a74b6a935d1a2ea741dd26.html?locale=en-US&version=2608.00): ví dụ cụ thể cần kiểm tra vòng đời nguồn và nội dung riêng.
