# Plan-to-produce: Từ kế hoạch đến xuất vật tư, sản xuất và nhập thành phẩm trong ERP

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Mô tả đầy đủ quy trình **plan-to-produce (P2P)** từ nhu cầu, kế hoạch sản xuất, tính nhu cầu vật tư, kiểm tra công suất đến phát hành lệnh, xuất vật tư, ghi nhận thực hiện và nhập kho thành phẩm.
2. Phân biệt kế hoạch ở mức tổng hợp với kế hoạch thành phẩm, đề xuất cung ứng vật tư và lịch thực thi tại phân xưởng.
3. Hiểu cách dữ liệu gốc như BOM, routing, lead time, tồn khả dụng, định mức hao hụt, công suất và lịch làm việc chi phối kết quả lập kế hoạch.
4. Tính được nhu cầu sản xuất, nhu cầu vật tư ròng và tải năng lực trong một ví dụ có số liệu, đồng thời nhận diện các giả định làm kết quả thay đổi.
5. Xác định điểm bàn giao và trách nhiệm giữa kế hoạch, mua hàng, kho, sản xuất, chất lượng, kế toán và hệ thống tích hợp.
6. Thiết kế các kiểm soát cần có đối với phê duyệt lệnh, xuất kho, truy xuất lô, kiểm tra chất lượng, đối soát WIP và giá thành.
7. Xây dựng bộ kịch bản kiểm thử xuyên phòng ban cho triển khai ERP, chuẩn bị dữ liệu chuyển đổi và theo dõi chu kỳ vận hành đầu tiên.

## 1. Plan-to-produce là gì và bắt đầu, kết thúc ở đâu?

**Plan-to-produce** là chuỗi nghiệp vụ biến nhu cầu đối với sản phẩm thành kế hoạch cung ứng và công suất, thực hiện sản xuất, ghi nhận vật tư và hoạt động sản xuất, sau đó đưa sản phẩm hoàn thành vào tồn kho theo các điều kiện kiểm soát đã quy định.

Trong dự án **ERP_IMPLEMENTATION**, quy trình này là một luồng xuyên suốt (*end-to-end process*). Không thể thiết kế riêng phần “lệnh sản xuất” mà bỏ qua kết nối với dự báo, đơn bán, mua hàng, kho nguyên vật liệu, công đoạn sản xuất, kiểm tra chất lượng, định giá tồn kho và sổ kế toán. Mỗi bước chuyển trạng thái có thể tạo ra cam kết vật tư, nhu cầu mua, chứng từ kho, dữ liệu giá thành hoặc điều kiện giao hàng.

**Điểm bắt đầu** có thể là nhu cầu bán hàng, dự báo, nhu cầu bổ sung tồn kho thành phẩm, yêu cầu sản xuất theo đơn hàng hoặc yêu cầu giữa các nhà máy. **Điểm kết thúc được chọn cho bài này** là thành phẩm đã được ghi nhận đúng số lượng, tình trạng chất lượng, kho/vị trí, lô và giá trị tương ứng; nếu thành phẩm đang bị giữ kiểm tra, trạng thái đó phải được thể hiện rõ. Bàn giao cho giao hàng và ghi nhận doanh thu là luồng kế tiếp, không nằm trong phạm vi kết thúc chính của bài.

Một dòng công việc có thể được hình dung:

~~~mermaid
flowchart TD
    A["Đơn hàng / dự báo / mục tiêu tồn kho"] --> B["Kế hoạch cung cầu và kế hoạch thành phẩm"]
    B --> C["Chạy MRP: đối chiếu BOM, tồn khả dụng, cung đã chốt"]
    C --> D["Đề xuất mua / điều chuyển nguyên vật liệu"]
    C --> E["Đề xuất lệnh sản xuất"]
    E --> F["Kiểm tra công suất, lịch và khả năng có vật tư"]
    D --> F
    F --> G{"Đủ điều kiện phát hành lệnh?"}
    G -- "Chưa" --> H["Giải quyết thiếu vật tư / quá tải / đổi lịch"]
    H --> C
    G -- "Có" --> I["Phát hành lệnh, đặt giữ và chuẩn bị vật tư"]
    I --> J["Xuất vật tư / cấp phát cho sản xuất"]
    J --> K["Ghi nhận công đoạn, sản lượng, hao hụt, WIP"]
    K --> L["Kiểm tra chất lượng theo yêu cầu"]
    L --> M{"Đạt điều kiện nhập/kho khả dụng?"}
    M -- "Không" --> N["Cách ly / làm lại / loại bỏ theo quy trình"]
    N --> K
    M -- "Có" --> O["Nhập kho thành phẩm và đối soát"]
    O --> P["Chốt lệnh, phân tích chênh lệch và bàn giao"]
~~~

Đây là **sơ đồ tham chiếu**, không phải trạng thái mặc định của một sản phẩm ERP. Doanh nghiệp sản xuất theo đơn (*make-to-order*), sản xuất để dự trữ (*make-to-stock*), sản xuất theo quy trình (*process manufacturing*) và lắp ráp rời rạc (*discrete manufacturing*) có thể dùng các chứng từ, nhánh và điểm kiểm soát khác nhau.

### Các mô hình đáp ứng nhu cầu thường gặp

| Mô hình | Tín hiệu tạo kế hoạch | Điểm cần làm rõ khi triển khai |
|---|---|---|
| **Make-to-stock (MTS)** | Dự báo, kế hoạch tồn kho, mức bổ sung | Độ chính xác dự báo, mục tiêu tồn, chính sách bổ sung |
| **Make-to-order (MTO)** | Đơn hàng khách đã đủ điều kiện | Liên kết đơn bán–lệnh sản xuất, giao hẹn, thay đổi đơn |
| **Assemble-to-order (ATO)** | Đơn hàng quyết định cấu hình lắp ráp từ thành phần chuẩn bị sẵn | BOM theo cấu hình, tồn bán thành phẩm, thời gian lắp ráp |
| **Engineer-to-order (ETO)** | Thiết kế/kỹ thuật theo đơn, sau đó mới chốt BOM và lệnh | Phiên bản thiết kế, thay đổi kỹ thuật, vật tư mua dài hạn |
| **Sản xuất theo lô/quy trình** | Nhu cầu theo công thức, mẻ, thời hạn sử dụng hoặc dây chuyền | Batch size, yield, potency, chất lượng và truy xuất lô |

Quy trình triển khai phải chọn những biến thể thực sự có trong doanh nghiệp, không suy từ tên phương pháp sang bộ chức năng ERP chắc chắn có sẵn.

## 2. Phân biệt các tầng kế hoạch

Một nguyên nhân gây lỗi phổ biến là xem mọi loại “kế hoạch sản xuất” như một bảng số lượng duy nhất. Trên thực tế, từng tầng có độ chi tiết và mục tiêu riêng.

| Tầng | Câu hỏi trả lời | Đầu ra điển hình | Chân trời tham khảo |
|---|---|---|---|
| Kế hoạch kinh doanh / S&OP (nếu tổ chức áp dụng) | Khả năng đáp ứng nhu cầu theo nhóm sản phẩm và nguồn lực tổng thể ra sao? | Kế hoạch cung–cầu tổng hợp, phương án năng lực | Trung và dài hạn |
| **Master Production Schedule (MPS)** | Sản phẩm cuối cùng cần có bao nhiêu, vào thời điểm nào? | Số lượng thành phẩm theo kỳ, mốc cần hoàn tất | Theo tuần/ngày phù hợp doanh nghiệp |
| **Material Requirements Planning (MRP)** | Cần vật tư và bán thành phẩm nào, bao nhiêu và vào lúc nào? | Nhu cầu ròng, đề xuất lệnh sản xuất/mua/điều chuyển | Theo lead time của cấu trúc sản phẩm |
| **Capacity Requirements Planning (CRP)** | Tải công đoạn có vượt năng lực sẵn có không? | Báo cáo tải máy/nhân sự và điểm nghẽn | Theo trung tâm làm việc và kỳ |
| Lập lịch chi tiết / điều độ | Lệnh nào chạy trên nguồn lực nào và theo thứ tự nào? | Lịch dây chuyền, thứ tự lệnh, kế hoạch ca | Theo ngày/ca/giờ |
| Thực thi sản xuất | Đã xuất gì, làm được bao nhiêu, chất lượng thế nào? | Nhật ký thực thi, WIP, tiêu hao, thành phẩm, scrap | Theo giao dịch/sự kiện |

**MRP tính theo vật tư và thời điểm**; bản thân một phép chạy MRP thông thường chưa chứng minh lịch đề xuất là khả thi về máy móc, nhân công hoặc thay khuôn. **Kiểm tra năng lực** phải xét thêm lịch làm việc, công suất và các lệnh đã chiếm dụng. Một số giải pháp có lập lịch hữu hạn; cần xác minh bằng PoC hoặc tài liệu phù hợp thay vì giả định tính năng đó luôn hiện diện.

Các tầng kế hoạch thường có chu kỳ rà soát và người phê duyệt khác nhau. Khi dự án triển khai ERP, cần xác định kỳ cập nhật, “cửa sổ đóng băng” kế hoạch, phương thức xử lý ưu tiên đơn hàng và ai được sửa lệnh đã phát hành.

## 3. Dữ liệu gốc quyết định chất lượng kế hoạch

Một ERP có thể tính toán nhất quán nhưng vẫn đưa ra kế hoạch sai nếu cấu hình dữ liệu đầu vào sai. Trước khi thử chu trình plan-to-produce, xác định **ai sở hữu**, **ai được thay đổi** và **bằng chứng kiểm tra** của các thực thể chính.

| Dữ liệu | Ý nghĩa | Ví dụ lỗi ảnh hưởng |
|---|---|---|
| Item master / mã sản phẩm | Loại hàng, đơn vị tính, trạng thái, chính sách kế hoạch và kho | Nhầm đơn vị kg–g, vật tư bị khóa vẫn được đề xuất |
| **Bill of Materials (BOM)** | Quan hệ thành phẩm–cấu phần, định mức, tỷ lệ hao hụt, ngày hiệu lực | Thiếu linh kiện, nhân đôi định mức, dùng phiên bản cũ |
| Routing / recipe / công đoạn | Trình tự, máy, lao động, thời gian setup và chạy | Tính thiếu công suất, bỏ qua công đoạn kiểm tra |
| Work center và lịch | Năng lực, ca, lịch bảo trì, ngày nghỉ, hiệu suất khả dụng | Xếp lịch vào thời gian dừng máy |
| Lead time | Thời gian mua, sản xuất, kiểm tra, chuyển kho | Vật tư đến sau ngày dự kiến bắt đầu |
| Tồn kho theo trạng thái | Tồn vật lý và phần thực sự được dùng cho kế hoạch | Tính cả lô cách ly hoặc tồn bị đặt giữ |
| Nguồn cung đang mở | PO, điều chuyển, lệnh sản xuất đã xác nhận | MRP đề xuất mua thêm vì bỏ sót cung chắc chắn |
| Tồn an toàn và lot size | Quy tắc giữ dự phòng, bội số đặt hàng, lô tối thiểu | Mua thiếu so với tối thiểu hoặc tạo lệnh không khả thi |
| Quy tắc truy xuất lô/serial | Lô đầu vào, hạn sử dụng, lô thành phẩm, quan hệ genealogy | Không xác định lô nguyên liệu khi thu hồi hàng |
| Chính sách chất lượng và kiểm soát | Kết quả kiểm trước xuất, trước nhận, xử lý hàng lỗi | Đưa vật tư chưa đạt vào lệnh hoặc mở bán thành phẩm lỗi |
| Cost master / tài khoản | Đơn giá, trung tâm chi phí, đối tượng tính giá, phương pháp tồn kho | Chênh lệch WIP, tồn kho và sổ kế toán |

**Quy tắc ngày hiệu lực đặc biệt quan trọng.** Nếu một lệnh phải dùng BOM phiên bản B từ ngày D10, kế hoạch và xuất vật tư phải thống nhất phiên bản áp dụng; không thể tự động thay sang phiên bản C mới công bố mà không quản lý thay đổi. Với sản phẩm có serial hoặc batch, cần kiểm tra cả hiệu lực theo lô, ngày và đơn vị sản xuất nếu doanh nghiệp áp dụng.

### Tình huống dễ bị bỏ sót: tồn khả dụng khác tồn vật lý

Một kho báo có 1.200 đơn vị nguyên vật liệu. Tuy nhiên, 100 đơn vị bị cách ly chờ kiểm tra, 150 đơn vị đã giữ cho lệnh khác và 50 đơn vị bị khóa do lỗi kiểm đếm. Phần có thể cấp cho kế hoạch mới **có thể chỉ là 900 đơn vị** nếu tất cả trạng thái và giữ chỗ đó làm giảm tồn khả dụng theo quy tắc doanh nghiệp.

Không phải ERP nào cũng trừ tồn giữ chỗ, hàng kiểm tra và nhu cầu chưa chốt giống nhau. Định nghĩa tồn khả dụng trong dự án phải nêu rõ trạng thái nào được tính, thời điểm chốt và cách tránh **trừ hai lần một lượng tồn**.

## 4. Từ nhu cầu thành phẩm đến kế hoạch sản xuất

Nhu cầu kế hoạch có thể gồm đơn hàng chắc chắn, dự báo chưa được tiêu thụ, kế hoạch bổ sung tồn và nhu cầu nội bộ. Để tránh tính trùng, cần quy định **cơ chế consumption giữa forecast và đơn hàng**.

Ví dụ: dự báo 1.000 đơn vị cho một kỳ; sau đó phát sinh 600 đơn bán thuộc đúng kỳ và nhóm sản phẩm đó. Nếu chính sách là **đơn bán tiêu thụ dự báo**, nhu cầu tổng có thể vẫn là 1.000, không tự động thành 1.600. Phải kiểm tra định nghĩa forecast consumption theo doanh nghiệp, sản phẩm và khoảng thời gian.

### Công thức nhu cầu ròng đơn giản

Đối với một kỳ mà nguồn cung đều khả dụng trước ngày cần hàng:

**Nhu cầu sản xuất ròng = Nhu cầu đã xác nhận + Tồn mục tiêu cuối kỳ − Tồn khả dụng đầu kỳ − Nguồn cung đã xác nhận đến hạn.**

Nếu kết quả âm, nhu cầu mới có thể bằng 0. Lượng sản xuất thực tế còn phụ thuộc quy tắc lô, bội số, hiệu lực công thức, sản lượng dự kiến và các ràng buộc khác.

Công thức trên là **minh họa tổng hợp một kỳ**, chưa phải thuật toán đầy đủ cho lập kế hoạch theo thời gian. Hệ thống cần cân đối cung–cầu theo từng mốc, xét ngày khả dụng, lead time, mức ưu tiên, tồn bị khóa, nhu cầu phụ thuộc và các đơn đang mở.

### Lập kế hoạch theo thời gian, không chỉ theo tổng số

Một nguồn cung đến cuối tháng không thể dùng để thỏa đơn phải giao đầu tháng. Vì vậy, khi chạy MRP:

1. Ghi nhu cầu theo **ngày cần hàng** và mức ưu tiên.
2. Liên kết nguồn cung khả dụng theo **ngày hoàn tất/nhận đủ điều kiện**.
3. Tính tồn dự kiến theo từng mốc, so với mức tồn mục tiêu.
4. Tạo đề xuất mua, sản xuất hoặc điều chuyển có ngày cần nhận và ngày phải phát hành.
5. Đưa cảnh báo khi lead time khiến ngày phải phát hành đã ở trong quá khứ.

**Pegging** (nếu hệ thống hỗ trợ) cho biết một nhu cầu vật tư thuộc đơn hàng hoặc lệnh nào. Khi hủy hoặc thay đổi đơn bán, cần xác định liệu nhu cầu nguyên vật liệu có được điều chỉnh, giữ lại do đã cam kết mua hay được tái phân bổ.

## 5. Từ BOM đến nhu cầu nguyên vật liệu

BOM là cấu trúc cấu phần cần để sản xuất. Ví dụ một thành phẩm TP-X cần:

| Cấu phần | Định mức cho 1 TP-X | Đơn vị |
|---|---:|---|
| NVL-A | 2 | chiếc |
| NVL-B | 1 | chiếc |

Nếu kế hoạch sản xuất 850 TP-X và chưa xét hao hụt, **nhu cầu gộp** theo BOM là:

- NVL-A: 850 × 2 = **1.700 chiếc**.
- NVL-B: 850 × 1 = **850 chiếc**.

Phân biệt:

- **Gross requirement:** tổng định mức vật tư cần cho các lệnh.
- **Available supply:** tồn và nguồn cung dùng được vào đúng thời điểm.
- **Net requirement:** phần còn thiếu sau khi xét cung, tồn an toàn và quy tắc lập kế hoạch.
- **Planned order:** đề xuất mua hoặc lệnh sản xuất; chưa mặc nhiên là PO/lệnh đã được phê duyệt.
- **Released order:** chứng từ đã được phê duyệt/phát hành theo quyền và điều kiện của doanh nghiệp.

Với BOM nhiều cấp, MRP phải tính từ thành phẩm xuống bán thành phẩm và vật tư nguyên liệu, đồng thời xét các lệnh/cung bán thành phẩm đã có. Nếu hai thành phẩm dùng chung một vật tư, cần cộng nhu cầu theo kỳ và đối tượng kế hoạch đúng cách, tránh tạo trùng đơn mua do tính từng lệnh độc lập rồi bỏ qua tồn dùng chung.

### Hao hụt, yield và thay thế vật tư

Nếu tỷ lệ thành phẩm đạt là 98% và phải thu được **850 thành phẩm tốt**, số lượng đưa vào sản xuất theo mô hình yield đơn giản là:

**Số lượng bắt đầu = làm tròn lên(850 / 0,98) = 868 đơn vị.**

Khi đó định mức vật tư có thể cần tính cho **868 đơn vị bắt đầu**, hoặc được xử lý bằng hệ số hao hụt và BOM theo quy tắc ERP. Không được vừa nhân thêm 868 rồi tiếp tục áp dụng một hệ số hao hụt 2% vào cùng phần tiêu hao nếu điều đó là **tính hao hụt hai lần**.

Tương tự, việc thay vật tư A bằng A2 phải có danh mục vật tư thay thế, giới hạn chất lượng, định mức quy đổi, chính sách phê duyệt và truy xuất lô. Không xem “cùng tên” là đủ bằng chứng thay thế.

## 6. Kiểm tra vật tư, công suất và khả năng thực thi

Sau khi có nhu cầu, kế hoạch cần qua ít nhất hai câu hỏi độc lập:

1. **Đủ vật tư vào ngày lệnh bắt đầu không?** Xét lượng còn khả dụng, PO/điều chuyển đúng ngày, kiểm tra chất lượng đầu vào, vật tư được đặt giữ cho lệnh khác và hạn sử dụng.
2. **Đủ công suất để hoàn tất đúng hạn không?** Xét lịch ca, khả dụng máy, thời gian setup, công đoạn, nhân sự có kỹ năng, công suất tại điểm nghẽn và các lệnh khác.

Cách tính sơ bộ năng lực:

**Giờ tải cần = Số lượng dự kiến × thời gian chạy chuẩn/đơn vị + tổng thời gian setup + thời gian công đoạn bổ sung cần chiếm nguồn lực.**

**Giờ khả dụng = Số nguồn lực tương đương × giờ/ca × số ca hoặc ngày × tỷ lệ khả dụng có cơ sở.**

Đây là phép kiểm tra tổng hợp. Để xếp lịch thực tế, cần xét công đoạn có thứ tự trước–sau, mỗi máy có đặc tính riêng, tài nguyên dùng chung, setup theo chuyển đổi mã hàng và khả năng chạy song song. Không cộng công suất của hai máy nếu chúng không thể làm cùng một công đoạn hoặc không đáp ứng yêu cầu kỹ thuật.

### Chọn cách xử lý quá tải

| Tình huống | Phương án thường xét | Điều kiện quyết định |
|---|---|---|
| Máy quan trọng quá tải | Đổi thứ tự lệnh, thêm ca, phân công máy tương đương, thuê ngoài | Năng lực, chất lượng, chi phí, thẩm quyền |
| Vật tư không kịp về | Dời lệnh, điều chuyển, tìm nguồn thay thế được duyệt | Lead time, thay thế hợp lệ, cam kết giao |
| Thiếu nhân sự có kỹ năng | Điều chỉnh ca, đào tạo/điều động hoặc giảm tải | An toàn, năng lực và quy định làm việc |
| Cần đổi thứ tự mã hàng | Gom lệnh theo setup, điều chỉnh lot size | Ảnh hưởng hạn giao, vệ sinh/chuyển đổi |
| Hàng bị cách ly chất lượng | Không cấp phát, chọn lô đạt hoặc đổi lịch | Kết quả kiểm, truy xuất, quyền cho xuất |

Không ép lệnh sang trạng thái “có thể thực hiện” chỉ vì tổng công suất theo tháng đủ. **Ngày cần hàng** và **thời điểm từng công đoạn** mới quyết định khả thi.

## 7. Tạo, duyệt và phát hành lệnh sản xuất

Một **lệnh sản xuất** (*production/manufacturing order*) chuyển đề xuất thành cam kết thực thi. Trước khi phát hành, hệ thống hoặc quy trình cần kiểm tra những điều kiện do doanh nghiệp quy định.

| Thông tin trên lệnh | Mục đích |
|---|---|
| Mã lệnh, nhà máy, loại lệnh và trạng thái | Định danh và phân quyền giao dịch |
| Thành phẩm, số lượng, đơn vị, ngày bắt đầu/kết thúc | Cam kết về sản lượng và thời hạn |
| BOM và routing có hiệu lực, phiên bản kỹ thuật | Xác định vật tư, công đoạn và quy trình được phép |
| Nguồn cấp vật tư và kho nhận thành phẩm | Tránh nhầm địa điểm, số lượng và quyền sở hữu |
| Work center, người chịu trách nhiệm, lịch | Điều độ nguồn lực và trách nhiệm |
| Dữ liệu lô/serial/quality | Truy xuất và kiểm soát sản phẩm |
| Định mức và cơ sở tính giá | Đối chiếu tiêu hao, WIP và giá thành |
| Liên kết nhu cầu | Đơn bán, kế hoạch, dự báo hoặc lệnh cấp trên |
| Người duyệt và thời điểm duyệt | Kiểm soát phát hành, thay đổi và ghi dấu vết |

Vòng trạng thái minh họa:

~~~text
PROPOSED -> PLANNED -> APPROVED / RELEASED -> IN_PROGRESS
                                      |
                                      v
                          PARTIAL_RECEIPT / PARTIAL_ISSUE
                                      |
                                      v
                             COMPLETED -> CLOSED

Các nhánh ngoại lệ: ON_HOLD, CANCELLED, REWORK, SCRAP,
CHANGE_PENDING hoặc các trạng thái khác theo cấu hình.
~~~

Mỗi hệ thống ERP có mô hình trạng thái riêng; những nhãn trên dùng để mô tả **hành vi cần kiểm chứng**, không phải tên nút bắt buộc. Cần chỉ rõ thao tác nào đổi tồn, đổi dự toán, mở quyền xuất vật tư, chấp nhận báo cáo sản xuất hoặc tạo bút toán.

### Điểm kiểm soát trước phát hành

- BOM và routing đã được kỹ thuật/chủ quy trình chấp thuận.
- Đúng nhà máy, kho, đơn vị tính, phiên bản và định mức.
- Nhu cầu không tạo trùng với lệnh đã phát hành.
- Mức chấp nhận thiếu vật tư và mức chấp nhận quá tải đã có chủ thể quyết định.
- Điều kiện chất lượng, an toàn, kỹ thuật và quyền phê duyệt được đáp ứng.
- Lệnh được khóa hoặc quản lý phiên bản sau phát hành; thay đổi cần lưu lịch sử và đánh giá tác động.

Một lệnh **đã tạo** chưa chắc là lệnh **được phép cấp vật tư**. Điều kiện này cần được đưa vào phân quyền ERP và test âm tính.

## 8. Chuẩn bị và xuất vật tư cho sản xuất

Đây là điểm chuyển giao quan trọng giữa **kho nguyên vật liệu** và **sản xuất**. Một hệ thống có thể có các cơ chế:

- **Picking / kitting:** kho chọn vật tư theo lệnh, gom bộ và bàn giao.
- **Issue to production:** xác nhận xuất, chuyển giá trị hoặc số lượng từ kho sang đối tượng lệnh/WIP tùy mô hình.
- **Staging / transfer:** chuyển vật tư tới khu vực chờ hoặc vị trí trên dây chuyền; chưa chắc là ghi nhận tiêu hao.
- **Backflush:** hệ thống tự ghi nhận tiêu hao theo định mức khi có sự kiện xác nhận sản lượng/công đoạn; cần làm rõ xử lý chênh lệch.
- **Manual consumption:** ghi số lượng sử dụng thực tế theo giao dịch, thường cần cho vật tư có giá trị, lô hoặc hao hụt biến động.

### Trách nhiệm theo điểm giao

| Bước | Bên chủ trì | Nội dung phải kiểm soát |
|---|---|---|
| Giữ vật tư cho lệnh | Kế hoạch / kho theo chính sách | Giữ đúng kho, ngày, lô và không vượt tồn khả dụng |
| Lập phiếu nhặt/chuyển | Kho | Đơn vị tính, lô, serial, vị trí và lượng yêu cầu |
| Kiểm tra vật tư trước cấp | Kho / chất lượng | Trạng thái cho phép sử dụng, FEFO nếu áp dụng, hạn sử dụng |
| Bàn giao thực tế | Kho và sản xuất | Số lượng thực giao, thiếu/thừa, người nhận và thời điểm |
| Ghi tiêu hao | Sản xuất / hệ thống theo cấu hình | Tiêu hao thật/định mức, sự kiện trigger, tránh ghi trùng |
| Hoàn trả vật tư dư | Sản xuất và kho | Lô/nguồn xuất, tình trạng, định giá và chứng từ trả |
| Đối soát xuất–tiêu hao | Kế toán giá thành / sản xuất | Chênh lệch định mức, sai lệnh, âm tồn, WIP |

**Không đánh đồng chuyển vị trí với tiêu hao.** Vật tư được chuyển từ kho trung tâm tới vị trí cạnh dây chuyền có thể vẫn thuộc tồn kho vật tư. Ghi tiêu hao vào WIP chỉ xảy ra tại sự kiện được doanh nghiệp định nghĩa; nếu vừa ghi khi chuyển kho vừa backflush khi hoàn tất có thể làm **trừ tồn hai lần**.

### Các tình huống bắt buộc làm rõ

1. Xuất một phần vật tư và sản xuất một phần đơn hàng có được phép không?
2. Nếu lô đã được cấp bị cảnh báo chất lượng, lệnh nào phải giữ hoặc truy ngược?
3. Khi thay thế vật tư có được cập nhật BOM/lệnh và xin duyệt không?
4. Vật tư dư được trả đúng lô với giá trị nào?
5. Nếu công đoạn bị hủy hoặc làm lại, giao dịch đã xuất cần đảo hoặc điều chỉnh theo cách nào?
6. Khi tích hợp WMS/MES, ai là nguồn sự thật cho **sự kiện xuất thực** và cách ngăn xử lý lại trùng?

## 9. Ghi nhận sản xuất và theo dõi WIP

**Work in process (WIP)** biểu thị phần nguyên vật liệu, lao động và chi phí sản xuất đang nằm trong quá trình chế biến, theo chính sách hạch toán và cấu hình của doanh nghiệp.

Ở cấp thực thi, lệnh có thể phát sinh:

- Bắt đầu/dừng công đoạn, thời gian máy và nhân công.
- Số lượng bắt đầu, số lượng tốt, số lượng lỗi, sản phẩm dở dang và số lượng làm lại.
- Vật tư đã cấp, đã tiêu hao thực, vật tư hoàn trả và vật tư bổ sung.
- Chuyển công đoạn, bán thành phẩm, chuyển vị trí WIP.
- Kiểm tra chất lượng tại công đoạn, thông số đo và kết quả.
- Thay đổi máy/ca/lô, downtime và nguyên nhân.

### Quy tắc bảo toàn số lượng

Với một công đoạn đơn giản, nếu đơn vị đo và phân loại không đổi:

**Số lượng đầu vào công đoạn = Số tốt đã chuyển tiếp + Số loại bỏ + Số còn dở dang + Các khoản điều chỉnh hợp lệ được giải thích.**

Khi có công đoạn sinh đồng sản phẩm/phụ phẩm hoặc thay đổi đơn vị tính/khối lượng, phải dùng quy tắc cân bằng vật chất/khối lượng thích hợp, không cộng đơn giản số chiếc của các loại sản phẩm khác nhau.

Ví dụ: nhận 100 chi tiết, chuyển tiếp 93 chi tiết đạt, loại 2 chi tiết và còn 5 đang chờ làm lại. Phương trình cân bằng là **100 = 93 + 2 + 5**. Nếu hệ thống báo chuyển tiếp 96, loại 2 và còn 5 thì xuất hiện chênh lệch 3; cần tìm nguyên nhân trước khi hoàn tất lệnh.

### Những điểm cần bàn giao giữa ERP và MES

Nếu có hệ thống quản lý thực thi sản xuất (*MES*), xác định:

- Hệ thống nào phát hành lệnh, gán lịch và ghi nhận công đoạn.
- Hệ thống nào quản lý số liệu thực, thời gian chạy, số lượng đạt/lỗi và kiểm tra chất lượng.
- Thời điểm truyền sự kiện về ERP; mã giao dịch và thời gian phát sinh.
- Cách chống trùng khi MES gửi lại sau mất kết nối.
- Cách xử lý các sự kiện đến sai thứ tự hoặc sửa một số lượng đã báo cáo.
- Cách so khớp số lượng xuất vật tư, tiêu hao, sản lượng và tồn WIP theo lệnh.
- Cơ chế ghi nhận lỗi, tái xử lý có kiểm soát và đóng ngoại lệ.

Không thiết kế chỉ cho đường truyền thành công. Khi MES gửi “hoàn thành 50 chiếc” hai lần, ERP phải có quy tắc nhận biết sự kiện trùng hoặc hậu kiểm đối soát, không được âm thầm ghi thành 100 chiếc.

## 10. Kiểm soát chất lượng và nhập kho thành phẩm

**Sản xuất xong** và **được phép dùng/bán** là hai trạng thái có thể khác nhau. Một số doanh nghiệp cho phép nhập thành phẩm vào tồn bị giữ (*quality hold/quarantine*) rồi kiểm tra; nơi khác chỉ cho nhập thành phẩm sau kiểm tra đạt. Cần mô tả rõ:

1. **Điều kiện hoàn tất công đoạn:** kết quả đo, số lượng, nhân sự xác nhận.
2. **Điều kiện tạo chứng từ nhập thành phẩm:** lệnh, sản phẩm, vị trí, lô/serial, sản lượng tốt và kiểm soát trùng.
3. **Tình trạng chất lượng khi nhập:** chờ kiểm, đạt và cho phép sử dụng, không đạt hoặc cách ly.
4. **Hệ quả với tồn khả dụng:** có thể dùng cho cam kết giao hàng hay vẫn bị khóa.
5. **Định giá nhập:** phương pháp tính giá và thời điểm ghi sổ được cấu hình.
6. **Đối soát với lệnh:** số lượng đã hoàn tất, số đã nhận, phần còn dở dang và hàng loại.
7. **Khóa/đóng lệnh:** điều kiện không còn chứng từ chờ, chênh lệch chưa xử lý hoặc điều chỉnh cần phê duyệt.

### Truy xuất nguồn gốc thành phẩm

Khi nguyên liệu có quản lý lô, phải lưu được quan hệ:

~~~text
Lô NVL-A-11 -----\
                  \--> Lệnh SX-015 --> Lô TP-X-07
Lô NVL-B-04 -----/          |
                            +--> Phiếu xuất vật tư
                            +--> Nhật ký công đoạn
                            +--> Kết quả chất lượng
                            +--> Phiếu nhập thành phẩm
~~~

Khi phát hiện lô NVL-A-11 có vấn đề, doanh nghiệp cần truy ra lệnh, lô thành phẩm và các giao dịch sử dụng liên quan trong phạm vi dữ liệu được phép. Ngược lại, từ một lô thành phẩm cần truy về những lô nguyên liệu và chứng từ đã góp phần tạo ra nó.

Đặc biệt trong sản xuất nhiều mẻ, chia/gộp lô, tái chế hoặc sản xuất thuê ngoài, sơ đồ quan hệ có thể nhiều–nhiều. Quy tắc truy xuất không được chỉ lưu “lô nguyên liệu cuối cùng” nếu thực tế đã dùng nhiều lô.

## 11. Giá thành, WIP và đối soát với kế toán

Kết nối plan-to-produce tới tài chính giúp nhận diện sai lệch mà sơ đồ kho thuần túy không thể phát hiện.

Những đối tượng và giá trị cần phân biệt:

- **Giá thành kế hoạch/định mức:** cơ sở lập ngân sách, tính dự kiến hoặc phân tích chênh lệch.
- **Tiêu hao thực tế:** lượng vật tư thực sự đã được ghi nhận cho lệnh.
- **Chi phí chuyển đổi:** lao động, máy, chi phí sản xuất chung theo chính sách phân bổ.
- **WIP:** giá trị đang nằm ở sản phẩm dở dang.
- **Giá trị thành phẩm nhập kho:** được xác định theo phương pháp tính giá và thời điểm ghi sổ.
- **Chênh lệch:** sai khác giữa định mức và thực tế về lượng, giá, năng suất hoặc phân bổ.

### Dòng giá trị khái niệm

~~~text
Tồn kho nguyên vật liệu
        |
        | Ghi nhận xuất/tiêu hao hợp lệ
        v
WIP / chi phí theo lệnh
        |
        | Lao động và chi phí chuyển đổi
        v
Giá trị sản xuất hoàn thành
        |
        | Nhận thành phẩm theo phương pháp tính giá
        v
Tồn kho thành phẩm

Đối soát: xuất NVL -> WIP -> hoàn thành -> nhập thành phẩm -> sổ cái.
~~~

**Đây là sơ đồ logic, không phải bộ bút toán chuẩn cho mọi ERP.** Có hệ thống ghi nhận theo giá chuẩn, có hệ thống tính giá thực tế cuối kỳ, có hệ thống dùng tài khoản chênh lệch, hấp thụ chi phí hoặc chỉ chuyển giá trị vào thời điểm khóa sổ. Bút toán và tài khoản phải do kế toán cùng chủ giải pháp xác nhận.

### Những sai lệch cần kiểm tra

| Chênh lệch | Câu hỏi kiểm chứng |
|---|---|
| Vật tư xuất kho nhiều hơn vật tư tiêu hao | Có chuyển sang khu chờ, cấp dư, trả kho chưa ghi hoặc ghi trùng không? |
| Lệnh đã hoàn tất nhưng WIP còn giá trị | Có chứng từ nhập chưa hạch toán, công đoạn chưa kết thúc, chi phí chưa phân bổ không? |
| Thành phẩm nhập nhiều hơn sản lượng được xác nhận | Có giao dịch nhập trùng, khác đơn vị tính hoặc thiếu log thực thi không? |
| Tồn vật lý và tồn sổ lệch | Mốc chốt nào, kho nào, giao dịch đang chuyển tiếp hoặc bị treo nào? |
| Chênh giá thành bất thường | Do giá mua, định mức, hao hụt, năng suất, setup hay phân bổ chi phí? |
| Không khớp số lượng theo lô | Có chia/gộp lô, rework, hàng loại hoặc nhập sai lô không? |

Khi đi vào dự án thực, xác định **sự kiện làm phát sinh hạch toán**, ngày chứng từ, ngày ghi sổ, kỳ tài chính và quyền điều chỉnh. Không tự ý đảo bút toán hoặc chuyển sang kỳ khác để “làm khớp” báo cáo mà không có phê duyệt và giải trình.

## 12. Ví dụ xuyên suốt có số liệu: TP-X từ nhu cầu đến nhập kho

*Tất cả số liệu, ngày D, mã hàng, chi phí và giả định dưới đây phục vụ bài học, không đại diện cho một doanh nghiệp hoặc cấu hình ERP cụ thể. Ví dụ dùng mô hình lắp ráp rời rạc, tỷ lệ thành phẩm đạt 100% ở kế hoạch để tập trung vào truy vết vật tư và công suất.*

### 12.1. Dữ liệu đầu vào được chốt để tính

Doanh nghiệp cần đáp ứng **1.000 TP-X** trước ngày D15. Nhóm kế hoạch xác nhận:

| Dữ liệu về TP-X | Số lượng | Ghi chú |
|---|---:|---|
| Nhu cầu thành phẩm đến D15 | 1.000 chiếc | Đã loại trừ tính trùng dự báo–đơn bán |
| Thành phẩm khả dụng tại D0 | 120 chiếc | Có thể dùng cho nhu cầu |
| Thành phẩm đang về chắc chắn trước D15 | 80 chiếc | Nguồn cung đã chốt, không tính trùng vào tồn |
| Tồn thành phẩm phải giữ lại sau D15 | 50 chiếc | Mức tồn an toàn trong ví dụ |
| Lot size sản xuất | Bội số 50 chiếc | Đủ điều kiện cho lệnh mới |
| BOM có hiệu lực | A: 2 chiếc; B: 1 chiếc cho 1 TP-X | Chưa xét hao hụt |
| Thời gian chạy chuẩn | 0,08 giờ máy/TP-X | Tổng giờ máy theo đơn vị hoàn thành |
| Setup | 2 giờ/máy cho 2 máy chạy song song | Tổng 4 giờ setup |
| Năng lực | 2 máy tương đương, 8 giờ/ngày, 5 ngày D10–D14 | Hệ số khả dụng kế hoạch 90% |

Kết quả nhu cầu ròng:

**1.000 + 50 − 120 − 80 = 850 TP-X.**

850 chia hết cho lot size 50, do đó kế hoạch minh họa tạo **một lệnh 850 chiếc hoặc nhóm lệnh có tổng 850 chiếc**, tùy quy tắc phân lô và giới hạn công nghệ. Lệnh cần hoàn thành trước ngày D15 và vật tư phải sẵn sàng khi bắt đầu vào D10.

Số **50 chiếc tồn an toàn** là mục tiêu cuối kỳ sau khi đáp ứng 1.000 chiếc, không phải 50 chiếc bổ sung cho từng lệnh hoặc từng kho nếu chính sách không quy định như vậy.

### 12.2. Nổ BOM và tính vật tư ròng

Từ 850 TP-X:

- Nhu cầu gộp NVL-A = **850 × 2 = 1.700 chiếc**.
- Nhu cầu gộp NVL-B = **850 × 1 = 850 chiếc**.

Các nguồn cung dưới đây đều được giả định **khả dụng trước khi bắt đầu sản xuất D10** và không thuộc lệnh khác:

| Vật tư | Nhu cầu gộp | Tồn khả dụng hiện tại | Cung chắc chắn đến trước D10 | Tồn an toàn cần giữ | Nhu cầu ròng bổ sung |
|---|---:|---:|---:|---:|---:|
| NVL-A | 1.700 | 950 | 300 | 100 | **550** |
| NVL-B | 850 | 400 | 0 | 50 | **500** |

Cách tính:

- A = 1.700 + 100 − 950 − 300 = **550 chiếc**.
- B = 850 + 50 − 400 − 0 = **500 chiếc**.

Sau khi phần mua bổ sung về đúng hạn và được chấp thuận sử dụng:

- A: 950 + 300 + 550 = **1.800**, cấp theo định mức 1.700, còn **100**.
- B: 400 + 500 = **900**, cấp theo định mức 850, còn **50**.

Cả hai lượng tồn cuối bằng mức tồn an toàn giả định. Nếu PO mới chỉ về sau D10, kết quả “đủ vật tư” không còn đúng; phải lập lại kế hoạch thời gian, giao hàng hoặc nguồn cung. Nếu lot size mua tối thiểu, bội số mua, hao hụt hoặc số lượng tồn bị giữ khác giả định, lượng mua cũng thay đổi.

**Phân biệt đề xuất với mua hàng thật:** 550 A và 500 B trước tiên là nhu cầu ròng theo MRP. Việc phát PO hoặc điều chuyển phải đi qua nguồn mua, lead time, ngân sách, kiểm soát chất lượng và phê duyệt theo quy trình mua hàng của doanh nghiệp.

### 12.3. Kiểm tra năng lực và lập lịch

Tải chạy để sản xuất 850 TP-X:

**850 × 0,08 = 68 giờ máy.**

Hai máy cần setup 2 giờ mỗi máy nên tải tổng:

**68 + 2 + 2 = 72 giờ máy.**

Năng lực khả dụng trong năm ngày D10–D14:

**2 máy × 8 giờ/ngày × 5 ngày × 90% = 72 giờ máy.**

Nếu chia đồng đều 425 TP-X/máy:

- Mỗi máy cần 425 × 0,08 = **34 giờ chạy**.
- Cộng **2 giờ setup** = **36 giờ/máy**.
- Mỗi máy khả dụng 8 × 5 × 90% = **36 giờ**.

Kế hoạch **vừa đủ theo mô hình đơn giản**, hoàn toàn không có đệm. Dừng máy, chênh lệch thời gian setup, thiếu công nhân hoặc thành phẩm lỗi đều có thể làm chậm D15. Tính khả thi còn phụ thuộc nguyên liệu có đến trước khi chạy không và hai máy có thật sự tương đương, có thể vận hành song song như giả định không.

Khi lập kế hoạch thật, PMO và kế hoạch sản xuất cần nêu rủi ro **không có buffer**, chuẩn bị phương án xử lý được duyệt: cấp thêm ca, lùi giao hàng, phân lô, giảm tải hoặc tăng năng lực. Không tự suy từ tổng 72 giờ rằng phân xưởng chắc chắn giao đúng hạn.

### 12.4. Tạo lệnh, cấp vật tư và ghi nhận sản xuất

Dòng chứng từ và sự kiện dự kiến:

| Thời điểm / bước | Sự kiện | Chứng từ/bằng chứng và điểm kiểm soát |
|---|---|---|
| Trước D10 | Phê duyệt nhu cầu 850 TP-X | Kế hoạch sản xuất; đã tránh tính trùng nhu cầu |
| Trước D10 | Xác nhận đủ A/B sau nguồn cung | PO/điều chuyển, trạng thái QC, tồn khả dụng |
| D10 | Phát hành lệnh SX-015 | BOM/routing đúng phiên bản, người duyệt |
| D10 | Kho nhặt và bàn giao A/B | Phiếu xuất theo lệnh, lô vật tư, số lượng thực giao |
| D10–D14 | Hai máy thực hiện các công đoạn | Số bắt đầu, số đạt/lỗi, thời gian, vật tư tiêu hao |
| Khi hoàn thành | Kiểm tra theo tiêu chí chất lượng | Kết quả kiểm và điều kiện cho nhập |
| Trước D15 | Nhập 850 TP-X đủ điều kiện | Phiếu nhập TP, mã lô, kho, vị trí, tình trạng QC |
| Sau nhập | Đối chiếu, tính giá và đóng lệnh | Vật tư, WIP, TP, sai lệch và sổ kế toán |

Tình huống này giả định **850 chiếc thành phẩm tốt** và không có thành phẩm loại. Đó là một giả định cho phép tính kế hoạch và lượng nhập. Nếu thực tế chỉ có 840 chiếc đạt, phải ghi số lượng đạt thật, xử lý 10 chiếc còn thiếu theo trạng thái thực (đang làm lại, loại bỏ hoặc chờ kiểm), đồng thời rà soát khả năng đáp ứng đơn và mức tồn cuối kỳ.

### 12.5. Phân tích tiêu hao và giá thành minh họa

Giả sử định mức và chi phí tiêu chuẩn:

| Thành phần | Lượng chuẩn / TP-X | Chi phí tiêu chuẩn / đơn vị | Chi phí chuẩn / TP-X |
|---|---:|---:|---:|
| NVL-A | 2 chiếc | 40.000 VND | 80.000 VND |
| NVL-B | 1 chiếc | 25.000 VND | 25.000 VND |
| Chi phí chuyển đổi | — | — | 30.000 VND |
| **Tổng** | | | **135.000 VND** |

Chi phí chuẩn cho 850 TP-X:

**850 × 135.000 = 114.750.000 VND.**

Giả sử hệ thống ghi nhận **tiêu hao thực** cho 850 TP-X đạt chất lượng là **1.710 chiếc A** và **852 chiếc B**, còn chi phí chuyển đổi thực bằng 850 × 30.000 = **25.500.000 VND**. Giữ đơn giá vật tư như bảng để tách riêng chênh lệch **lượng**:

- Chi phí vật tư chuẩn: 1.700 × 40.000 + 850 × 25.000 = **89.250.000 VND**.
- Chi phí vật tư thực: 1.710 × 40.000 + 852 × 25.000 = **89.700.000 VND**.
- **Chênh lệch vật tư theo lượng = 450.000 VND bất lợi**, gồm 10 A × 40.000 = 400.000 VND và 2 B × 25.000 = 50.000 VND.
- Tổng chi phí minh họa theo lượng vật tư thực và chuyển đổi thực: 89.700.000 + 25.500.000 = **115.200.000 VND**.
- Sai khác so với chi phí chuẩn: 115.200.000 − 114.750.000 = **450.000 VND**.

Do tiêu hao thực **cao hơn định mức**, kho phải có cơ sở xuất bổ sung 10 A và 2 B. Nếu đã lập kế hoạch để giữ tồn an toàn đúng mức, số xuất bổ sung khiến tồn vật tư còn:

- A = 1.800 − 1.710 = **90**, thấp hơn mức 100 dự định.
- B = 900 − 852 = **48**, thấp hơn mức 50 dự định.

Hệ thống hoặc người kế hoạch cần ghi nhận cảnh báo, điều chỉnh nhu cầu bổ sung theo chính sách và xem xét nguyên nhân hao hụt, **không âm thầm chỉnh số xuất về định mức** để giữ báo cáo đẹp.

**Lưu ý về kế toán:** Những phép tính trên minh họa phân tích chi phí. Số tiền và thời điểm ghi vào WIP, thành phẩm, tài khoản chênh lệch, giá vốn hay kỳ kế toán phụ thuộc phương pháp giá chuẩn/giá thực tế và cấu hình hạch toán đã được chấp thuận. Không lấy tổng chi phí 115.200.000 VND làm bút toán “nhập TP” bắt buộc nếu ERP thực tế ghi theo giá chuẩn và chuyển chênh lệch vào tài khoản riêng.

### 12.6. Đối soát chuỗi giao dịch

Tới thời điểm đóng lệnh, nhóm cần đối chiếu ít nhất:

1. **Nhu cầu kế hoạch:** D15 cần 1.000 TP-X và giữ tồn an toàn 50.
2. **Lệnh sản xuất:** SX-015 phát hành 850 TP-X, đúng BOM/routing và nguồn cung.
3. **Cấp phát:** A/B xuất theo lệnh, lô, lượng dự kiến so với thực.
4. **Thực thi:** công đoạn và số lượng đạt được xác nhận, không ghi trùng.
5. **Chất lượng:** 850 chiếc có điều kiện nhập/khả dụng đúng chính sách.
6. **Nhập thành phẩm:** tổng 850 TP-X từ SX-015, kho/lô/trạng thái đúng.
7. **Tồn cuối dự kiến:** nếu 1.000 chiếc đã xuất đáp ứng nhu cầu, TP-X còn 120 + 80 + 850 − 1.000 = **50 chiếc**.
8. **WIP và giá thành:** vật tư đã xuất, chi phí chuyển đổi, chênh lệch và tồn WIP cuối kỳ có giải trình.

Nếu 80 TP-X từ nguồn cung đã chốt không về đúng hạn, tồn sau đáp ứng 1.000 không thể còn 50 như kế hoạch; phải cập nhật dự báo tồn và cam kết. Mọi số liệu chỉ kết luận khi **ngày chốt, kho, pháp nhân và trạng thái tồn** trùng nhau.

## 13. Trách nhiệm và bàn giao xuyên phòng ban

| Bên tham gia | Trách nhiệm chính | Nhận từ | Bàn giao tới |
|---|---|---|---|
| Bán hàng / quản lý nhu cầu | Cung cấp đơn bán, dự báo và mức ưu tiên | Khách hàng/thị trường | Kế hoạch tổng hợp, MPS |
| Kế hoạch sản xuất | Lập MPS/MRP, đề xuất lệnh và ngày cần vật tư | Nhu cầu, tồn, công suất | Mua hàng, kho, điều độ |
| Mua hàng | Xác nhận nguồn cung, ngày nhận và khả năng thay thế được duyệt | Đề xuất MRP, thông số nhà cung cấp | Kho, kế hoạch |
| Kho nguyên vật liệu | Quản lý tồn khả dụng, lô, vị trí, picking và xuất trả | Cung mua, yêu cầu cấp vật tư | Sản xuất, kế toán |
| Sản xuất / MES | Thực hiện lệnh, xác nhận công đoạn, báo sản lượng và tiêu hao | Lệnh phát hành, vật tư | QC, kho TP, kế toán |
| Chất lượng | Kiểm tra vật tư, công đoạn và thành phẩm; quyết định trạng thái theo quyền | Mẫu/lô và quy tắc kiểm | Kho, sản xuất, kế hoạch |
| Kho thành phẩm | Nhận đúng sản lượng, lô, vị trí, trạng thái chất lượng | Sản xuất và QC | Bán hàng/giao hàng, kế toán |
| Kế toán giá thành / tài chính | Đối chiếu vật tư–WIP–TP, xử lý chi phí và chốt kỳ | Chứng từ kho, sản xuất, cost master | Báo cáo quản trị, sổ cái |
| Quản trị dữ liệu / CNTT | Quản lý master, tích hợp, lỗi giao dịch và quyền | Chính sách, dữ liệu/thiết kế được duyệt | Các phòng ban |

Ma trận cần được cụ thể hóa thành **quyền thực hiện, quyền phê duyệt và trách nhiệm xác minh**. Chẳng hạn, việc kho nhập số lượng không có nghĩa kho được phê duyệt cho phép dùng lô không đạt chất lượng. Người quản trị hệ thống có thể sửa cấu hình kỹ thuật nhưng không tự có quyền phê duyệt BOM hoặc điều chỉnh chênh lệch giá thành.

### Những điểm quyết định cần ghi vào decision log

- Chọn MTS hay MTO cho từng nhóm sản phẩm và quy tắc forecast consumption.
- Chọn phiên bản BOM/routing có hiệu lực, xử lý thay thế và ngày chuyển sang phiên bản mới.
- Quy định tồn khả dụng, tồn an toàn, lot size, lead time và trạng thái chất lượng.
- Chọn cách cấp phát vật tư, thời điểm tiêu hao và điều kiện dùng backflush.
- Chọn nguồn sự thật giữa ERP, WMS và MES; cách chống trùng/tái xử lý.
- Quy định nhập thành phẩm khi chưa kiểm QC hay chỉ sau khi QC đạt.
- Phương pháp tính giá, đối tượng WIP và cách phân tích chênh lệch.

Mỗi quyết định quan trọng nên có lựa chọn thay thế, lý do, người duyệt, ngày hiệu lực và các tài liệu kiểm thử chịu ảnh hưởng.

## 14. Tích hợp ERP với WMS, MES, PLM và các hệ thống khác

Trong một triển khai thực tế, plan-to-produce có thể đi qua nhiều hệ thống chuyên dụng. Ranh giới cần được thiết kế theo **nghiệp vụ sở hữu dữ liệu**, không chỉ theo màn hình.

| Luồng tích hợp | Dữ liệu/sự kiện chính | Rủi ro kiểm soát |
|---|---|---|
| PLM/kỹ thuật → ERP | BOM, revision, routing, hiệu lực | Dùng sai phiên bản gây thiếu linh kiện hoặc sai quy trình |
| ERP ↔ WMS | Tồn, vị trí/lô, picking, xuất trả, nhập TP | Mất sự kiện, xuất/nhập trùng, nhầm đơn vị |
| ERP ↔ MES | Lệnh, công đoạn, thực thi, sản lượng, tiêu hao, lỗi | Trạng thái đến sai thứ tự, chênh WIP, event replay |
| ERP ↔ QMS | Kết quả kiểm, chất lượng lô, release/hold | Dùng hàng chưa đạt hoặc bán hàng chưa được phép |
| ERP ↔ tài chính | Tồn kho, WIP, giá thành, chênh lệch | Số lượng đúng nhưng sổ kế toán sai kỳ/giá trị |
| ERP ↔ kế hoạch bên ngoài | Nhu cầu, nguồn cung, năng lực và lịch | Dùng snapshot cũ hoặc tạo lệnh trùng |

### Yêu cầu kỹ thuật cần nêu trong thiết kế

1. **Mã giao dịch định danh:** mỗi sự kiện xuất/nhập/xác nhận có khóa tham chiếu bền vững để chống trùng.
2. **Thứ tự và phụ thuộc:** không ghi nhận thành phẩm không có lệnh hợp lệ; xử lý sự kiện đến sớm hoặc trễ.
3. **Giao dịch bị lỗi:** phải có thông báo, hàng chờ/đối tượng retry, người sở hữu và cơ chế đối soát.
4. **Chênh lệch trạng thái:** ERP báo hoàn thành nhưng WMS chưa nhập, hoặc MES báo tiêu hao nhưng ERP chưa nhận.
5. **Đơn vị tính và quy đổi:** ghi rõ quy tắc theo sản phẩm/lô và hạn chế làm tròn.
6. **Ngày hiệu lực và thời điểm:** phân biệt ngày phát sinh, thời điểm nhận và ngày hạch toán; thống nhất múi giờ.
7. **Truy xuất lô/serial:** duy trì quan hệ từ lô nguyên liệu đến lô thành phẩm sau mọi điểm chuyển giao.
8. **Phân quyền và audit:** tài khoản tích hợp chỉ có quyền cần thiết, có dấu vết sửa/tái xử lý.
9. **Giới hạn và SLA:** tần suất đồng bộ, thời gian phục hồi và bộ công cụ giám sát dựa trên nhu cầu được duyệt.

Khi một giao dịch tích hợp thất bại, không được giải quyết bằng cách **nhập tay song song và giữ nguyên bản tin chờ** nếu chưa có cơ chế ngăn nhập trùng khi hệ thống chạy lại. Đây là một tình huống bắt buộc thử trong SIT.

## 15. Bộ kiểm soát và kịch bản SIT/UAT xuyên suốt

### 15.1. Ma trận kiểm soát trọng yếu

| Rủi ro | Kiểm soát cần thiết | Bằng chứng chấp nhận |
|---|---|---|
| Tạo trùng nhu cầu/lệnh | Forecast consumption, liên kết nhu cầu, phê duyệt lệnh | Không phát sinh đề xuất/lệnh trùng khi chạy lại |
| Thiếu vật tư lúc bắt đầu | MRP theo ngày, tồn khả dụng và xác nhận nguồn cung | Cảnh báo thiếu có ngày/vật tư/lệnh rõ |
| Dùng BOM sai phiên bản | Hiệu lực revision và phê duyệt thay đổi | Lệnh ghi đúng BOM tại thời điểm được duyệt |
| Phát hành lệnh không đúng quyền | Phân quyền tạo, duyệt, release và sửa | Tài khoản thiếu quyền bị từ chối, audit đầy đủ |
| Xuất vật tư bị giữ QC | Trạng thái tồn và chặn cấp phát | Hệ thống từ chối lô hold đúng cấu hình |
| Xuất/tiêu hao trùng | Transaction ID, cơ chế xử lý idempotent/đối soát | Replay không nhân đôi tồn và WIP |
| Sai lô nguyên liệu–thành phẩm | Quét/chọn lô và genealogy | Truy ngược được đúng lô dùng trong sản xuất |
| Nhập TP trước khi đạt điều kiện QC | Workflow chất lượng và trạng thái tồn | TP hold không được tính là khả dụng cho bán |
| WIP/sổ kế toán lệch | Đối chiếu kho–sản xuất–tài chính theo kỳ | Chênh lệch được tìm, giải thích và xử lý đúng quyền |
| Đóng lệnh khi còn giao dịch lỗi | Kiểm tra chứng từ chờ, số lượng và giá trị | Không cho đóng hoặc phát cảnh báo theo quy tắc |

### 15.2. Kịch bản kiểm thử có tính liên phòng ban

| Test ID | Tình huống | Kỳ vọng chính | Nhóm xác nhận |
|---|---|---|---|
| E2E-01 | Nhu cầu thành phẩm và MRP với tồn/cung hợp lệ | Tính đúng lệnh dự kiến và nhu cầu vật tư | Kế hoạch, mua hàng |
| E2E-02 | Nguồn cung đến muộn hơn ngày bắt đầu lệnh | Phát hiện thiếu đúng thời điểm, không kết luận “đủ vật tư” | Kế hoạch, kho |
| E2E-03 | BOM đổi revision sau khi lệnh phát hành | Áp dụng quy trình quản lý thay đổi, không đổi ngầm | Kỹ thuật, sản xuất |
| E2E-04 | Tài khoản kho cố phát hành lệnh khi không có quyền | Bị chặn, có audit trail | Kiểm soát nội bộ, CNTT |
| E2E-05 | Cấp lô vật tư đang bị quality hold | Bị chặn hoặc xử lý theo ngoại lệ được duyệt | QC, kho |
| E2E-06 | Xuất một phần và trả lại vật tư dư | Kho, lệnh và WIP đối soát được | Kho, sản xuất, kế toán |
| E2E-07 | MES gửi cùng xác nhận sản lượng hai lần | Một sự kiện có hiệu lực, không ghi nhận nhập trùng | Sản xuất, tích hợp |
| E2E-08 | Có hàng loại, làm lại và hoàn thành một phần | Sản lượng tốt/lỗi/WIP nhất quán | Sản xuất, QC |
| E2E-09 | Nhập thành phẩm chờ kiểm và thử cấp cho đơn bán | Tồn chất lượng chưa đạt không được sử dụng | QC, kho, bán hàng |
| E2E-10 | Hoàn thành lệnh có tiêu hao vượt định mức | Thể hiện chênh lượng, tồn, WIP và quyền xử lý | Kế toán giá thành, sản xuất |
| E2E-11 | Mất kết nối WMS/MES và gửi lại khi phục hồi | Không mất/trùng giao dịch, có báo cáo đối soát | Tích hợp, vận hành |
| E2E-12 | Đóng lệnh còn số dư WIP hoặc chứng từ chờ | Được chặn/đánh dấu ngoại lệ đúng chính sách | Kế toán, sản xuất |

**Đầu vào từng test case** phải gồm vai trò, nhà máy, kho, sản phẩm, BOM/routing, dữ liệu tồn, nguồn cung, ngày chạy và số dư kiểm soát. **Đầu ra** phải có số lượng, trạng thái, giá trị nếu áp dụng, log và kết quả người có thẩm quyền xác nhận. Không coi “màn hình báo Success” là bằng chứng đủ cho một giao dịch xuyên nhiều hệ thống.

### 15.3. SIT và UAT kiểm tra khác nhau ở đâu?

- **SIT:** kiểm tra liên thông và tính nhất quán của giao dịch, dữ liệu, xử lý lỗi, retry, quyền kỹ thuật và kết quả hạch toán qua các hệ thống.
- **UAT:** chủ nghiệp vụ thực hiện và chấp nhận quy trình theo vai trò, biến thể sản phẩm, tình huống vận hành và tiêu chí đã duyệt.
- **Kiểm thử hiệu năng/khả năng phục hồi:** kiểm tra tải, độ trễ, phục hồi sau gián đoạn và khả năng đối soát theo SLA riêng.
- **Diễn tập cutover:** thực hành chuyển số dư/tồn/lệnh mở, chốt thời điểm và vận hành quy trình trong môi trường gần điều kiện triển khai.

Một PoC đạt khả thi về cấu hình BOM không thay thế SIT/UAT của toàn bộ chuỗi vật tư–sản xuất–kế toán.

## 16. Migration, cutover và chu kỳ vận hành đầu tiên

Plan-to-produce thường có **nhiều đối tượng đang dở dang** tại ngày chuyển đổi ERP, không chỉ số dư nguyên vật liệu và thành phẩm.

### 16.1. Các đối tượng cần lập phương án chuyển đổi

| Đối tượng | Câu hỏi ở thời điểm chốt |
|---|---|
| Item master, UOM, BOM, routing, revision | Bản nào có hiệu lực, ai xác nhận, dữ liệu lịch sử nào cần lưu? |
| Tồn nguyên vật liệu | Theo kho, vị trí, lô, trạng thái QC, chủ sở hữu và đơn vị tính nào? |
| Tồn bán thành phẩm/WIP | Lệnh nào đang mở, hoàn thành công đoạn nào, đã tiêu hao gì? |
| Lệnh sản xuất mở | Chuyển toàn bộ, đóng ở hệ cũ hay tách lệnh tại thời điểm cutover? |
| Nguồn cung đang mở | PO/điều chuyển nào chưa nhận hoặc nhận một phần? |
| Tồn thành phẩm | Số lượng, lô, chất lượng, giá trị và quyền sử dụng |
| Giá trị WIP và giá thành | Chi phí đã phát sinh, chưa phân bổ và cách đối soát sổ cái |
| Truy xuất lô | Dữ liệu lịch sử tối thiểu cần duy trì cho kiểm soát và thu hồi |
| Sự kiện tích hợp chờ | Bản tin WMS/MES đã gửi nhưng chưa nhận/ghi sổ |
| Lịch và công suất | Lệnh nào đang chiếm nguồn lực sau thời điểm chuyển đổi |

Việc chuyển lệnh đang dở dang có thể phức tạp do khác định nghĩa trạng thái và mức công đoạn giữa hai hệ thống. Phải định nghĩa **chính sách cutover cho từng nhóm lệnh**: hoàn tất/đóng ở hệ cũ, tái tạo phần còn lại ở hệ mới, chuyển tồn WIP ở điểm chốt hoặc cơ chế được chấp thuận khác.

### 16.2. Nguyên tắc đối soát tại cutover

Một bảng đối soát tối thiểu nên cho phép so sánh:

- **Nguyên vật liệu:** tổng và chi tiết theo SKU, kho, lô, trạng thái và giá trị.
- **Bán thành phẩm/WIP:** số lệnh mở, số lượng dở dang, vật tư đã tiêu hao, giá trị WIP theo chính sách.
- **Thành phẩm:** số lượng tốt, hàng bị giữ QC, lô/serial và giá trị tồn.
- **Nguồn cung và nhu cầu mở:** số lượng còn nhận/còn làm, ngày đến hạn, liên kết đơn.
- **Sự kiện giao dịch tại mốc chốt:** giao dịch đã ở hệ cũ, đang truyền, chưa xử lý và đã lên hệ mới.

Không có một ngưỡng chênh lệch “được phép” chung cho tất cả dữ liệu. **Tiêu chí nghiệm thu đối soát** do kế toán, data owner và chủ quy trình xác nhận theo yêu cầu kiểm soát của doanh nghiệp.

### 16.3. Hypercare sau go-live

Trong các chu kỳ đầu, nên theo dõi:

- Đề xuất MRP bất thường, lệnh thiếu vật tư hoặc bị quá tải.
- Chênh thời gian nhận vật tư và kế hoạch chạy.
- Giao dịch WMS/MES lỗi, gửi lặp hoặc không đồng bộ.
- Số lượng thành phẩm đã sản xuất nhưng chưa nhập, tồn quality hold.
- Vật tư xuất dư, trả chậm, âm tồn hoặc sai kho/lô.
- Chênh lệch WIP, giá thành, nhập kho và tồn sổ kế toán.
- Người dùng bị từ chối đúng/sai quyền, khó khăn trong kịch bản ngoại lệ.

Bàn giao cho vận hành cần có runbook, cách tìm giao dịch lỗi, tiêu chí chuyển cấp, quyền xử lý, lịch đối soát và người chịu trách nhiệm theo từng phân hệ. Không kết thúc hỗ trợ chỉ vì không còn lỗi hiển thị ở giao diện chính.

## 17. KPI và cách đo để cải thiện plan-to-produce

| Chỉ số | Cách đo tham khảo | Lưu ý |
|---|---|---|
| Schedule adherence | Lệnh/sản lượng hoàn thành đúng lịch so với kế hoạch đã chốt | Nêu phiên bản lịch và quy tắc tính đúng hạn |
| Material availability | Lệnh có đủ vật tư khả dụng tại thời điểm dự kiến bắt đầu / số lệnh cần chạy | Phân biệt tồn vật lý với tồn có thể cấp |
| Production attainment | Sản lượng tốt thực tế / sản lượng tốt dự kiến | Nêu kỳ, mã hàng và điều kiện chất lượng |
| First-pass yield | Số đơn vị đạt ngay ở lần đầu / số đơn vị qua công đoạn theo định nghĩa | Không trộn với yield cuối sau rework |
| Scrap rate | Số lượng/giá trị loại bỏ so với đầu vào hoặc sản lượng theo quy tắc | Xác định đơn vị, mẫu số và sản phẩm đa đầu ra |
| MRP exception backlog | Số cảnh báo thiếu/quá hạn/chênh lệch chưa xử lý theo mức nghiêm trọng | Cảnh báo cần gắn owner và hạn |
| Inventory accuracy | Mức khớp giữa sổ và kiểm kê theo phương pháp được duyệt | Kiểm theo kho/lô/trạng thái, không chỉ tổng công ty |
| WIP aging | Giá trị/số lượng WIP nằm quá thời gian mục tiêu | Cần tách hàng đang chờ QC, rework và sự cố |
| Cost variance | Chênh giá/lượng/năng suất/phân bổ so với cơ sở tính | Không gộp mọi nguyên nhân vào một con số |
| Integration reconciliation | Giao dịch nguồn và đích khớp theo kỳ và trạng thái | Kiểm tra cả thiếu, trùng, sai lô và thời điểm |

Ví dụ với sản xuất dự kiến 850 chiếc và thực tế 840 chiếc tốt: **production attainment = 840 / 850 = 98,82%** nếu định nghĩa chỉ số là số thành phẩm tốt hoàn thành trong kỳ chia sản lượng tốt kế hoạch. Chỉ số này chưa nói nguyên nhân là thiếu vật tư, thời gian máy, hàng lỗi hay giao dịch nhập chưa ghi; phải đối chiếu sự kiện sản xuất và tình trạng QC.

Mỗi KPI cần có chủ sở hữu, nguồn dữ liệu, kỳ đo, công thức, ngoại lệ và người xác nhận; tránh dùng số tự tổng hợp từ nhiều hệ thống có ngày chốt khác nhau.

## 18. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách khắc phục |
|---|---|---|
| Xem MRP là lịch sản xuất khả thi | Lệnh thiếu máy, nhân lực hoặc setup | Bổ sung kiểm tra công suất và điều độ theo ngày/ca |
| Dùng tồn vật lý như tồn khả dụng | Cấp phát hàng QC hold hoặc đã giữ cho lệnh khác | Thống nhất định nghĩa trạng thái và reservation |
| BOM/routing không theo ngày hiệu lực | Sản xuất bằng phiên bản sai | Quản lý revision, approval và ngày áp dụng |
| Cộng dự báo và đơn hàng chưa trừ phần tiêu thụ | Dư kế hoạch, mua dư vật tư | Thiết kế và kiểm tra forecast consumption |
| Tính hao hụt hai lần | MRP đặt mua thừa | Chuẩn hóa yield, scrap và công thức |
| Coi chuyển vật tư đến chuyền là đã tiêu hao và backflush thêm lần nữa | Âm tồn hoặc WIP sai | Phân biệt staging, issue và consumption |
| Chỉ kiểm thử lệnh sản xuất thành công | Lỗi thực tế khi hủy, rework, mất mạng | Thử thiếu, sai, trùng, trả, tạm giữ và phục hồi |
| Nhập thành phẩm chưa đạt chất lượng vào tồn bán được | Rủi ro giao hàng lỗi | Tách trạng thái nhập và release chất lượng |
| Bỏ qua lệnh/WIP mở trong migration | Sai tồn, công suất và số dư đầu kỳ | Quy định cách xử lý từng nhóm lệnh tại cutover |
| Không đối soát ERP–WMS–MES | Mất/trùng giao dịch sản xuất | Có mã giao dịch, log, lịch đối soát và retry an toàn |
| Đóng lệnh chưa xử lý chênh giá thành | WIP tồn đọng và sổ cái lệch | Điều kiện đóng lệnh, cost settlement theo chính sách |
| Trao quyền sửa phát hành lệnh quá rộng | Bỏ qua kiểm soát và mất dấu vết thay đổi | Rà soát vai trò, SoD và audit trail |

## 19. Mẫu mô tả một chu trình plan-to-produce

Có thể dùng biểu mẫu sau trong khảo sát, thiết kế hoặc workshop fit-gap:

~~~text
MÃ QUY TRÌNH / TÊN SẢN PHẨM / NHÀ MÁY:
LOẠI HÌNH SẢN XUẤT: MTS / MTO / ATO / ETO / THEO MẺ...
ĐIỂM BẮT ĐẦU / ĐIỂM KẾT THÚC:
NGUỒN NHU CẦU / NGÀY CẦN / NGƯỜI PHÊ DUYỆT:
CÁCH TIÊU THỤ DỰ BÁO BỞI ĐƠN HÀNG:
TỒN MỤC TIÊU / TỒN AN TOÀN / TRẠNG THÁI KHẢ DỤNG:
BOM / ROUTING / HIỆU LỰC / YIELD / LOT SIZE:
LEAD TIME VẬT TƯ / SẢN XUẤT / CHẤT LƯỢNG:
MÁY / CA / NĂNG LỰC / LỊCH BẢO TRÌ:
NGUYÊN TẮC CHẠY MRP / KIỂM TRA CÔNG SUẤT:
QUYỀN TẠO, DUYỆT, SỬA, PHÁT HÀNH LỆNH:
CẤP PHÁT, STAGING, BACKFLUSH, TIÊU HAO THỰC:
KIỂM SOÁT LÔ/SERIAL, CHẤT LƯỢNG, HÀNG CÁCH LY:
GIAO DIỆN ERP–WMS–MES–QMS, MÃ CHỐNG TRÙNG:
SẢN LƯỢNG TỐT / SCRAP / REWORK / WIP:
ĐIỀU KIỆN NHẬP THÀNH PHẨM / ĐÓNG LỆNH:
PHƯƠNG PHÁP TÍNH GIÁ / BÚT TOÁN / ĐỐI SOÁT:
TRƯỜNG HỢP NGOẠI LỆ VÀ NGƯỜI CÓ QUYỀN PHÊ DUYỆT:
CHỨNG TỪ, LOG VÀ BẰNG CHỨNG ĐỂ SIT/UAT:
ĐỐI TƯỢNG CẦN CHUYỂN ĐỔI VÀ NGÀY CHỐT CUTOVER:
CHỦ QUY TRÌNH, CÁC ĐƠN VỊ XÁC NHẬN:
CÂU HỎI CÒN MỞ / MÃ QUYẾT ĐỊNH / HẠN XỬ LÝ:
~~~

Mẫu này là một cách ghi đầy đủ các điều kiện cần làm rõ. Không phải quy trình nào cũng dùng đủ các trường; phần không áp dụng phải có lý do, thay vì để trống khiến người đọc tưởng đã hoàn tất.

## 20. Bài tập vận dụng

### Đề bài

Một doanh nghiệp lắp ráp TP-Y. Nhu cầu thành phẩm đến cuối kỳ là **620 chiếc**; tồn thành phẩm dùng được đầu kỳ **75 chiếc**, nguồn cung chắc chắn **45 chiếc** trước hạn và mức tồn cuối kỳ cần giữ **30 chiếc**.

Định mức cho một TP-Y: **3 chiếc NVL-C** và **2 chiếc NVL-D**. Không áp hao hụt trong phần tính cơ bản. Nguồn cung trước khi sản xuất:

| Vật tư | Tồn khả dụng | Cung chắc chắn đến trước ngày cần | Tồn an toàn |
|---|---:|---:|---:|
| NVL-C | 1.050 | 150 | 90 |
| NVL-D | 650 | 200 | 40 |

Lệnh sản xuất mới có bội số **20 chiếc**. Thời gian chạy chuẩn là **0,10 giờ máy/TP-Y**, setup dự kiến **4 giờ máy cho toàn bộ kế hoạch**, năng lực còn trống trong kỳ là **70 giờ máy** (các giá trị này đã xác nhận tương thích với cách tính công suất của xưởng).

Hãy thực hiện:

1. Tính nhu cầu sản xuất ròng, điều chỉnh theo bội số 20 và nêu hệ quả về tồn thành phẩm.
2. Tính nhu cầu gộp C/D và nhu cầu cung ứng ròng để giữ tồn an toàn.
3. So sánh giờ tải với 70 giờ máy khả dụng; nêu điều kiện nào cần kiểm tra tiếp trước khi phát hành.
4. Nêu những chứng từ, giao dịch và điểm kiểm soát từ phát hành lệnh đến nhập thành phẩm.
5. Đề xuất ba kịch bản SIT/UAT về vật tư, chất lượng và tích hợp; ít nhất một kịch bản phải thử tình huống lỗi.
6. Cho biết nếu sản xuất thực có hàng loại hoặc vật tư tiêu hao vượt định mức, cần đối soát những số liệu nào.

### Gợi ý tự đối chiếu (chỉ xem sau khi tự giải)

**Bước 1 — Nhu cầu thành phẩm:** 620 + 30 − 75 − 45 = **530 chiếc**. Do phải theo bội số 20, có thể đề xuất **540 chiếc** (27 lô tương đương), nếu quy tắc là làm tròn lên và không có giới hạn khác. Khi đáp ứng 620 chiếc, tồn cuối dự kiến là 75 + 45 + 540 − 620 = **40 chiếc**, cao hơn mức tối thiểu 30 là 10 chiếc. Không dùng 530 để nổ BOM rồi dùng 540 cho công suất: phải nhất quán sau quyết định lot size.

**Bước 2 — Nhu cầu vật tư từ 540 TP-Y:**

- C gộp = 540 × 3 = **1.620 chiếc**; cần bổ sung = 1.620 + 90 − 1.050 − 150 = **510 chiếc**.
- D gộp = 540 × 2 = **1.080 chiếc**; cần bổ sung = 1.080 + 40 − 650 − 200 = **270 chiếc**.

**Bước 3 — Công suất:** 540 × 0,10 + 4 = **58 giờ máy**. Theo tổng giờ máy đã cho thì còn **12 giờ máy đệm** trước các điều kiện chưa xét. Cần kiểm tra thứ tự công đoạn, thiết bị phù hợp, giờ làm việc theo ngày, tình trạng bảo trì, thời điểm vật tư được nhận/kiểm đạt, khả năng chạy lệnh theo lot size và các nguồn lực khác.

**Bước 4 — Truy vết:** nhu cầu → MRP và bản kế hoạch được duyệt → lệnh TP-Y theo đúng BOM/routing → xác nhận vật tư khả dụng → xuất đúng lô/định mức → xác nhận công đoạn/sản lượng → QC → nhập kho đúng lô/trạng thái → đối soát WIP và chứng từ giá trị.

**Bước 5 — SIT/UAT:** có thể thử không cho xuất lô C bị quality hold; làm một phần lệnh và trả vật tư dư; giả lập MES gửi trùng xác nhận hoàn thành để bảo đảm ERP không nhập TP trùng; thử nhập TP chưa đạt QC; thử xử lý thiếu D do PO về muộn.

**Bước 6 — Chênh lệch:** đối chiếu lượng vật tư đã cấp, lượng đã tiêu hao, lượng hoàn trả, số sản phẩm tốt/lỗi/đang làm lại, tồn tại các vị trí WIP, định mức của sản lượng thực, giá trị WIP/TP và tài khoản chênh lệch theo phương pháp tính giá được duyệt.

Những phép tính chỉ đúng cho giả định **toàn bộ nguồn cung đến đúng hạn, có thể sử dụng, chưa giữ cho nhu cầu khác và không có hao hụt**. Trong ERP thực tế, việc đặt mua, chia lệnh và chọn ngày phát hành còn cần lead time và kiểm tra năng lực theo lịch.

## 21. Ghi nhớ

Plan-to-produce là chuỗi liên kết từ **nhu cầu → kế hoạch thành phẩm → MRP → năng lực → lệnh sản xuất → xuất vật tư → thực thi/WIP → chất lượng → nhập thành phẩm → đối soát giá thành**. Một công đoạn chạy đúng nhưng không cập nhật hoặc không đối soát với công đoạn sau vẫn có thể làm sai tồn kho, số dư tài chính, cam kết giao hàng và khả năng truy xuất lô.

Khi triển khai ERP, ưu tiên xác định **sự kiện nghiệp vụ làm thay đổi dữ liệu**, **người có quyền thực hiện**, **hệ thống giữ nguồn sự thật** và **bằng chứng để kiểm chứng đầu–cuối**. Những yếu tố đó giúp doanh nghiệp thiết kế tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, cutover, nghiệm thu và vận hành sau go-live một cách nhất quán.
